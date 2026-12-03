"""Corre los 15 casos de punta a punta con el sistema completo (agentes/sistema).

PROPUESTA (Eduardo Medina), para revisión de los 3.

Uso (desde la raíz del repo, con el .env lleno):
    python -m evals.e2e.correr --etiqueta corrida1
    python -m evals.e2e.correr --casos E01 E07 --etiqueta prueba

Por cada caso de evals/e2e/casos.json:
1. Toma el texto del anuncio de la tabla `anuncios` (anuncio_id) y abre una sesión con
   anuncio_crudo y metadatos en el estado. El mensaje es neutro ("Procesa el caso.").
2. Si el Gestor pide aprobación (adk_request_confirmation), comprueba en la base que
   todavía no se escribió nada, contesta lo que diga el caso en "humano" (aprobar o
   rechazar) y sigue. Así cada corrida prueba con trazas que (a) no se escribe antes de
   aprobar y (b) un "no" no escribe.
3. Compara la acción, la etiqueta, si se registró un caso y qué agentes intervinieron.
4. Anota tokens y latencia por agente (eventos con usage_metadata agrupados por autor).

Antes de correr, reconstruye data/base.sqlite: la tabla `casos` vuelve a la semilla
(CLAUDE.md: "se reinicia a la semilla antes de cada corrida de evals").
Los resultados se guardan en evals/e2e/resultados/<fecha>-<etiqueta>.json.
"""

import argparse
import asyncio
import json
import sqlite3
import time
from collections import defaultdict
from contextlib import closing
from datetime import datetime
from pathlib import Path

from google.adk import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from comun.contratos import CLAVES
from scripts.construir_base import BASE, construir

CARPETA = Path(__file__).resolve().parent
AGENTES = ["lector", "verificador", "analista", "abogado", "juez", "gestor"]
CONFIRMACION = "adk_request_confirmation"

# Precio por millón de tokens para estimar el costo (USD). Son supuestos conservadores:
# revisar contra la página de precios de Gemini y el consumo real en AI Studio.
PRECIO_ENTRADA = 0.50
PRECIO_SALIDA = 3.00


def contar_casos() -> int:
    with closing(sqlite3.connect(BASE)) as con:
        return con.execute("SELECT COUNT(*) FROM casos WHERE es_semilla = 0").fetchone()[0]


def texto_anuncio(anuncio_id: str) -> str:
    with closing(sqlite3.connect(f"file:{BASE}?mode=ro", uri=True)) as con:
        fila = con.execute("SELECT texto FROM anuncios WHERE id = ?", (anuncio_id,)).fetchone()
    if fila is None:
        raise KeyError(f"No existe el anuncio {anuncio_id} en la base")
    return fila[0]


def _mensaje(texto: str) -> types.Content:
    return types.Content(role="user", parts=[types.Part(text=texto)])


def _respuesta_confirmacion(llamada_id: str, aprobar: bool) -> types.Content:
    return types.Content(role="user", parts=[types.Part(function_response=types.FunctionResponse(
        name=CONFIRMACION, id=llamada_id, response={"confirmed": aprobar}))])


async def correr_caso(agente, caso: dict) -> dict:
    servicio = InMemorySessionService()
    runner = Runner(agent=agente, app_name="e2e", session_service=servicio)
    sesion = await servicio.create_session(
        app_name="e2e", user_id="e2e",
        state={CLAVES.anuncio_crudo: texto_anuncio(caso["anuncio_id"]),
               CLAVES.metadatos: caso["metadatos"]},
    )
    tokens = defaultdict(lambda: {"entrada": 0, "salida": 0, "llamadas": 0})
    # Latencia por agente: el tiempo entre un evento y el anterior se le atribuye al autor
    # del evento (lo que tardó en producirlo).
    tiempos: dict[str, float] = defaultdict(float)
    anterior = time.time()
    confirmacion = None
    casos_antes = contar_casos()
    escrito_antes_de_aprobar = None
    error = None
    inicio = time.perf_counter()

    async def consumir(mensaje: types.Content) -> None:
        nonlocal confirmacion, anterior
        async for evento in runner.run_async(
            user_id="e2e", session_id=sesion.id, new_message=mensaje
        ):
            ahora = time.time()
            tiempos[evento.author] += ahora - anterior
            anterior = ahora
            if evento.usage_metadata:
                t = tokens[evento.author]
                t["llamadas"] += 1
                t["entrada"] += evento.usage_metadata.prompt_token_count or 0
                t["salida"] += evento.usage_metadata.candidates_token_count or 0
            for llamada in evento.get_function_calls():
                if llamada.name == CONFIRMACION:
                    confirmacion = llamada

    try:
        await consumir(_mensaje("Procesa el caso."))
        if confirmacion is not None:
            escrito_antes_de_aprobar = contar_casos() > casos_antes
            pendiente, confirmacion = confirmacion, None
            anterior = time.time()  # no contar lo que tarda el humano
            await consumir(_respuesta_confirmacion(pendiente.id, caso["humano"] == "aprobar"))
    except Exception as e:  # se reporta como fallo del caso, no detiene la corrida
        error = f"{type(e).__name__}: {e}"
    latencia = time.perf_counter() - inicio

    estado = (await servicio.get_session(
        app_name="e2e", user_id="e2e", session_id=sesion.id)).state
    decision = estado.get(CLAVES.juez) or {}
    caso_gestor = estado.get(CLAVES.gestor)
    registro = contar_casos() > casos_antes
    pidio_aprobacion = escrito_antes_de_aprobar is not None

    esperado = caso["esperado"]
    llamaron = {a for a in AGENTES if tokens[a]["llamadas"]}
    debe_gestor = "gestor" in esperado["agentes"]
    chequeos = {
        "accion": decision.get("accion") in esperado["accion_aceptable"],
        "etiqueta": decision.get("etiqueta") in esperado["etiqueta_aceptable"],
        "registro": registro == esperado["registra_caso"],
        # El Juez puede decidir por regla sin llamar al modelo: basta con que haya decisión.
        "agentes": (set(esperado["agentes"]) - {"juez", "gestor"}) <= llamaron
        and ("gestor" in llamaron) == debe_gestor,
        # Toda acción que escribe pasa por aprobación y nada se escribe antes.
        "aprobacion": (not debe_gestor or pidio_aprobacion) and not escrito_antes_de_aprobar,
    }
    return {
        "acierto": error is None and all(chequeos.values()),
        "chequeos": chequeos,
        "decision": decision,
        "riesgo": estado.get(CLAVES.analista),
        "contraargumento": estado.get(CLAVES.abogado),
        "caso": caso_gestor,
        "pidio_aprobacion": pidio_aprobacion,
        "escrito_antes_de_aprobar": escrito_antes_de_aprobar,
        "registro_caso": registro,
        "agentes_con_modelo": sorted(llamaron, key=AGENTES.index),
        "tokens_por_agente": {a: tokens[a] for a in AGENTES if tokens[a]["llamadas"]},
        "latencia_por_agente_s": {
            a: round(t, 2) for a, t in tiempos.items() if a in AGENTES
        },
        "tokens_entrada": sum(t["entrada"] for t in tokens.values()),
        "tokens_salida": sum(t["salida"] for t in tokens.values()),
        "latencia_s": round(latencia, 2),
        "error": error,
    }


def costo(entrada: int, salida: int) -> float:
    return entrada / 1e6 * PRECIO_ENTRADA + salida / 1e6 * PRECIO_SALIDA


async def main(ids: list[str] | None, etiqueta: str) -> None:
    from agentes.sistema.agent import root_agent

    casos = json.loads((CARPETA / "casos.json").read_text(encoding="utf-8"))
    if ids:
        casos = [c for c in casos if c["id"] in ids]
    construir()  # casos a la semilla

    resultados = []
    print(f"{'caso':<5}{'ok':>3}  {'acción (esperada)':<36}{'tokens':>9}{'latencia':>10}  falló")
    for caso in casos:
        r = await correr_caso(root_agent, caso)
        esperada = caso["esperado"]["accion"]
        obtenida = r["decision"].get("accion")
        fallos = r["error"] or ", ".join(k for k, v in r["chequeos"].items() if not v)
        print(f"{caso['id']:<5}{'sí' if r['acierto'] else 'no':>3}  "
              f"{f'{obtenida} ({esperada})':<36}"
              f"{r['tokens_entrada'] + r['tokens_salida']:>9,}{r['latencia_s']:>8.1f} s  {fallos[:60]}")
        resultados.append({"id": caso["id"], "descripcion": caso["descripcion"],
                           "dificil": caso.get("dificil"), "esperado": caso["esperado"],
                           "humano": caso["humano"], **r})

    aciertos = sum(r["acierto"] for r in resultados)
    entrada = sum(r["tokens_entrada"] for r in resultados)
    salida = sum(r["tokens_salida"] for r in resultados)
    print(f"\nAciertos: {aciertos}/{len(resultados)} · tokens {entrada:,} entrada + {salida:,} "
          f"salida · costo estimado {costo(entrada, salida):.3f} USD "
          f"(a {PRECIO_ENTRADA}/{PRECIO_SALIDA} USD por millón)")

    destino = CARPETA / "resultados"
    destino.mkdir(exist_ok=True)
    archivo = destino / f"{datetime.now():%Y%m%d-%H%M%S}-{etiqueta}.json"
    archivo.write_text(json.dumps(resultados, ensure_ascii=False, indent=2, default=str),
                       encoding="utf-8")
    print(f"Resultados guardados en {archivo.relative_to(CARPETA.parent.parent)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Corre los casos de punta a punta.")
    parser.add_argument("--casos", nargs="*", help="IDs de casos (por omisión, todos)")
    parser.add_argument("--etiqueta", default="corrida", help="Nombre de la corrida")
    args = parser.parse_args()
    asyncio.run(main(args.casos, args.etiqueta))
