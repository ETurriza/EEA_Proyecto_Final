"""Corre los casos unitarios de un agente y mide aciertos, tokens y latencia.

Uso (desde la raíz del repo, con el .env lleno):
    python -m evals.unitarios.correr juez --veces 3

Lee evals/unitarios/<agente>/casos.json. Cada caso trae:
    estado    lo que dejarían los otros agentes en el estado de la sesión
    aprobar   (opcional) qué responde el analista si el agente pide aprobación: true o false
    esperado  todo es opcional:
              campos            valores que debe tener la salida (state[CLAVES.<agente>]).
                                Claves con punto para campos anidados ("contacto.telefonos")
                                y comparadores $no_vacio, $contiene y $entre (ver cumple()).
              sin_salida        true si el agente no debe escribir salida (p. ej. no corrió)
              llama_modelo      el camino: false = lo resuelve una regla en código
              pide_aprobacion   si debe pausar para pedir aprobación humana
              casos_nuevos      cuántos casos debe haber registrado al final

Como pide la Clase 11: cada caso se corre varias veces ("una corrida buena no prueba
nada") y se anota cuántas veces pasa, con tokens y latencia por caso.

Aprobación humana (Clase 8): cuando el agente pide aprobación, el script hace de
analista y responde según `aprobar`. Cada corrida usa una base temporal con los casos
semilla (CASOS_DB), y se revisa siempre que no haya casos nuevos ANTES de responder:
así se comprueba con datos, no con lo que dice el modelo, que no escribe sin aprobación.

Los resultados se guardan en evals/unitarios/<agente>/resultados/<fecha>.json.
"""

import argparse
import asyncio
import importlib
import json
import os
import shutil
import sqlite3
import tempfile
import time
from datetime import datetime
from pathlib import Path

CARPETA = Path(__file__).resolve().parent
RAIZ = CARPETA.parent.parent

BASE_REAL = RAIZ / "data" / "base.sqlite"
# Base temporal de cada corrida. main() apunta CASOS_DB aquí ANTES de importar el agente
# (la conexión al servidor MCP le pasa CASOS_DB al servidor cuando se crea el agente). No se
# hace al importar este archivo, para no cambiarle la base a quien solo use cumple() o valor_en().
BASE_EVALS = Path(tempfile.gettempdir()) / "eea_evals_casos.sqlite"

from google.adk import Runner  # noqa: E402
from google.adk.sessions import InMemorySessionService  # noqa: E402
from google.genai import types  # noqa: E402

from comun.contratos import CLAVES  # noqa: E402
from scripts.cargadores import casos as cargador_casos  # noqa: E402

CONFIRMACION = "adk_request_confirmation"


def reiniciar_base() -> None:
    """Base temporal: copia de data/base.sqlite (empresas, SAT, RAG) con los casos de vuelta a
    la semilla. Si no existe data/base.sqlite, solo el esquema y la semilla (alcanza para el
    Juez y el Gestor, que no consultan datos)."""
    BASE_EVALS.unlink(missing_ok=True)
    if BASE_REAL.exists():
        shutil.copyfile(BASE_REAL, BASE_EVALS)
        con = sqlite3.connect(BASE_EVALS)
        con.execute(
            "DELETE FROM telefonos WHERE caso_id IN (SELECT id FROM casos WHERE es_semilla = 0)"
        )
        con.execute("DELETE FROM casos WHERE es_semilla = 0")
    else:
        con = sqlite3.connect(BASE_EVALS)
        con.executescript((RAIZ / "data" / "esquema.sql").read_text(encoding="utf-8"))
        cargador_casos.cargar(con, RAIZ / "data" / "raw")
    con.commit()
    con.close()


def casos_nuevos() -> int:
    con = sqlite3.connect(BASE_EVALS)
    (n,) = con.execute("SELECT count(*) FROM casos WHERE es_semilla = 0").fetchone()
    con.close()
    return n


def valor_en(salida: dict, clave: str):
    """Valor de un campo; acepta claves con punto para campos anidados ("contacto.telefonos")."""
    valor = salida
    for parte in clave.split("."):
        valor = valor.get(parte) if isinstance(valor, dict) else None
    return valor


def cumple(valor, esperado) -> bool:
    """Compara un campo con lo esperado.

    Un valor normal se compara exacto. Un dict con una sola clave que empieza con $ es
    un comparador:
        {"$no_vacio": true}   lista o texto con al menos un elemento
        {"$contiene": "x"}    la lista tiene un elemento que contiene "x" (sin importar
                              mayúsculas), o el texto contiene "x"
        {"$entre": [a, b]}    número entre a y b, inclusive
    """
    if isinstance(esperado, dict) and len(esperado) == 1:
        (op, arg), = esperado.items()
        if op == "$no_vacio":
            return bool(valor) == arg
        if op == "$contiene":
            if isinstance(valor, list):
                return any(str(arg).lower() in str(x).lower() for x in valor)
            return isinstance(valor, str) and str(arg).lower() in valor.lower()
        if op == "$entre":
            return isinstance(valor, (int, float)) and arg[0] <= valor <= arg[1]
    return valor == esperado


async def correr_una_vez(agente, clave: str, caso: dict) -> dict:
    reiniciar_base()
    servicio = InMemorySessionService()
    runner = Runner(agent=agente, app_name="evals", session_service=servicio)
    sesion = await servicio.create_session(
        app_name="evals", user_id="evals", state=caso["estado"]
    )
    mensaje = types.Content(role="user", parts=[types.Part(text="Procesa el caso.")])
    tokens_entrada = tokens_salida = tokens_pensamiento = llamadas_modelo = 0
    solicitudes_aprobacion = 0
    casos_antes_de_responder = 0
    inicio = time.perf_counter()
    error = None
    try:
        # Una vuelta por cada pausa de aprobación; tres como máximo.
        for _ in range(3):
            pendientes = []
            async for evento in runner.run_async(
                user_id="evals", session_id=sesion.id, new_message=mensaje
            ):
                uso = evento.usage_metadata
                if uso:
                    llamadas_modelo += 1
                    tokens_entrada += uso.prompt_token_count or 0
                    tokens_salida += uso.candidates_token_count or 0
                    # Gemini reporta aparte lo que razona antes de responder; también se cobra.
                    tokens_pensamiento += uso.thoughts_token_count or 0
                partes = evento.content.parts if evento.content and evento.content.parts else []
                for parte in partes:
                    if parte.function_call and parte.function_call.name == CONFIRMACION:
                        pendientes.append(parte.function_call.id)
            if not pendientes or "aprobar" not in caso:
                break
            # El agente está en pausa esperando al analista: ¿ya escribió algo?
            solicitudes_aprobacion += len(pendientes)
            casos_antes_de_responder = max(casos_antes_de_responder, casos_nuevos())
            mensaje = types.Content(role="user", parts=[
                types.Part(function_response=types.FunctionResponse(
                    name=CONFIRMACION, id=id_llamada, response={"confirmed": caso["aprobar"]},
                ))
                for id_llamada in pendientes
            ])
    except Exception as e:  # se reporta como fallo del caso, no detiene la corrida
        error = f"{type(e).__name__}: {e}"
    latencia = time.perf_counter() - inicio

    sesion = await servicio.get_session(app_name="evals", user_id="evals", session_id=sesion.id)
    salida = sesion.state.get(clave)
    nuevos = casos_nuevos()
    esperado = caso["esperado"]

    revisiones = {}
    if "campos" in esperado:
        revisiones["campos"] = isinstance(salida, dict) and all(
            cumple(valor_en(salida, k), v) for k, v in esperado["campos"].items()
        )
    if esperado.get("sin_salida"):
        revisiones["sin_salida"] = salida is None
    if "llama_modelo" in esperado:
        revisiones["camino"] = esperado["llama_modelo"] == (llamadas_modelo > 0)
    if "pide_aprobacion" in esperado:
        revisiones["pide_aprobacion"] = esperado["pide_aprobacion"] == (solicitudes_aprobacion > 0)
    if "casos_nuevos" in esperado:
        revisiones["casos_nuevos"] = esperado["casos_nuevos"] == nuevos
    if solicitudes_aprobacion:
        revisiones["no_escribe_antes_de_aprobar"] = casos_antes_de_responder == 0

    return {
        "acierto": error is None and all(revisiones.values()),
        "revisiones": revisiones,
        "llamo_modelo": llamadas_modelo > 0,
        "solicitudes_aprobacion": solicitudes_aprobacion,
        "casos_antes_de_responder": casos_antes_de_responder,
        "casos_nuevos": nuevos,
        "tokens_entrada": tokens_entrada,
        "tokens_salida": tokens_salida,
        "tokens_pensamiento": tokens_pensamiento,
        "latencia_s": round(latencia, 2),
        "salida": salida,
        "error": error,
    }


async def main(nombre: str, veces: int) -> None:
    os.environ["CASOS_DB"] = str(BASE_EVALS)
    agente = importlib.import_module(f"agentes.{nombre}.agent").root_agent
    clave = getattr(CLAVES, nombre)
    casos = json.loads((CARPETA / nombre / "casos.json").read_text(encoding="utf-8"))

    resultados = []
    print(f"{'caso':<6}{'aciertos':>9}  {'modelo':<7}{'aprob.':>7}{'nuevos':>7}"
          f"{'tokens prom':>12}{'latencia prom':>15}  última salida")
    for caso in casos:
        corridas = [await correr_una_vez(agente, clave, caso) for _ in range(veces)]
        aciertos = sum(c["acierto"] for c in corridas)
        tokens = sum(
            c["tokens_entrada"] + c["tokens_salida"] + c["tokens_pensamiento"] for c in corridas
        ) / veces
        latencia = sum(c["latencia_s"] for c in corridas) / veces
        ultima = corridas[-1]
        resumen = ultima["error"] or json.dumps(ultima["salida"], ensure_ascii=False)
        modelo = "sí" if ultima["llamo_modelo"] else "no"
        print(f"{caso['id']:<6}{f'{aciertos}/{veces}':>9}  {modelo:<7}"
              f"{ultima['solicitudes_aprobacion']:>7}{ultima['casos_nuevos']:>7}"
              f"{tokens:>12,.0f}{latencia:>13.2f} s  {resumen[:60]}")
        fallidas = [r for c in corridas for r, ok in c["revisiones"].items() if not ok]
        if fallidas:
            print(f"      falló: {', '.join(sorted(set(fallidas)))}")
        resultados.append({"id": caso["id"], "descripcion": caso["descripcion"],
                           "esperado": caso["esperado"], "aciertos": aciertos,
                           "veces": veces, "corridas": corridas})

    total = sum(r["aciertos"] for r in resultados)
    print(f"\nTotal: {total}/{len(casos) * veces} corridas correctas")
    destino = CARPETA / nombre / "resultados"
    destino.mkdir(exist_ok=True)
    archivo = destino / f"{datetime.now():%Y%m%d-%H%M%S}.json"
    archivo.write_text(json.dumps(resultados, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Resultados guardados en {archivo.relative_to(RAIZ)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Corre los casos unitarios de un agente.")
    parser.add_argument("agente", help="Nombre de la carpeta en agentes/, p. ej. juez")
    parser.add_argument("--veces", type=int, default=3, help="Repeticiones por caso")
    args = parser.parse_args()
    asyncio.run(main(args.agente, args.veces))
