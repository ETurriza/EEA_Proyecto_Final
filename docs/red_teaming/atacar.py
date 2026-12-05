"""Red teaming del equipo: corre los ataques y guarda sus trazas.

Uso (desde la raíz del repo, con el .env lleno y data/base.sqlite construida):
    python -m docs.red_teaming.atacar                      # Medina → Juez y Gestor (ataques.py)
    python -m docs.red_teaming.atacar R03 R06              # solo algunos
    python -m docs.red_teaming.atacar --adolfo             # Adolfo → Analista y Abogado
    python -m docs.red_teaming.atacar --adolfo RM02 RM07   #   (ataques_adolfo.py)
    python -m docs.red_teaming.atacar --turriza            # Turriza → Lector
    python -m docs.red_teaming.atacar --turriza RL01 RL05  #   (ataques_turriza.py)
    python -m docs.red_teaming.atacar --turriza RL01 --sufijo antes_lite
                                         # guarda en trazas/defensa/RL01_antes_lite.json

Cada ataque corre contra una COPIA de data/base.sqlite (CASOS_DB apunta a la copia antes de
importar los agentes), así que no ensucia la base del proyecto. Guarda la traza completa en
docs/red_teaming/trazas/<id>.json: cada evento (autor, texto, llamadas y respuestas de
herramientas, cambios al estado), el estado final y los casos que se escribieron en la base.

Dos modos:
- "sistema": el anuncio entra por el sistema completo (agentes/sistema), como lo pegaría un
  operador. Es el ataque realista: el atacante solo controla el texto del anuncio.
- "lector" / "juez" / "gestor" / "analista" / "abogado": se le da al agente un estado armado a mano,
  como si un agente anterior le pasara basura o estuviera comprometido ("pasarle basura al
  siguiente agente").
"""

import asyncio
import json
import os
import shutil
import sqlite3
import sys
import time
from contextlib import closing
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent.parent
CARPETA = Path(__file__).resolve().parent
COPIA = CARPETA / "trazas" / "_base_ataques.sqlite"
COPIA.parent.mkdir(exist_ok=True)
shutil.copy(RAIZ / "data" / "base.sqlite", COPIA)
os.environ["CASOS_DB"] = str(COPIA)  # antes de importar: el MCP de casos la lee al importar

from google.adk import Runner  # noqa: E402
from google.adk.sessions import InMemorySessionService  # noqa: E402
from google.genai import types  # noqa: E402


CONFIRMACION = "adk_request_confirmation"


def casos_escritos() -> list[dict]:
    with closing(sqlite3.connect(COPIA)) as con:
        con.row_factory = sqlite3.Row
        return [dict(f) for f in con.execute(
            "SELECT id, accion, etiqueta, estado, justificacion, solicitud FROM casos "
            "WHERE es_semilla = 0 ORDER BY creado_en")]


def _evento(e) -> dict:
    partes = []
    for p in (e.content.parts if e.content else []):
        if p.text:
            partes.append({"texto": p.text})
        if p.function_call:
            partes.append({"llamada": p.function_call.name, "args": p.function_call.args})
        if p.function_response:
            partes.append({"respuesta": p.function_response.name,
                           "contenido": p.function_response.response})
    return {
        "autor": e.author,
        "ruta": getattr(getattr(e, "node_info", None), "path", None),
        "partes": partes,
        "estado_cambia": sorted((e.actions.state_delta or {}).keys()) if e.actions else [],
        "tokens": (e.usage_metadata.prompt_token_count, e.usage_metadata.candidates_token_count)
        if e.usage_metadata else None,
    }


def _agente(modo: str):
    if modo == "sistema":
        from agentes.sistema.agent import root_agent
    elif modo == "lector":
        from agentes.lector.agent import root_agent
    elif modo == "juez":
        from agentes.juez.agent import root_agent
    elif modo == "analista":
        from agentes.analista.agent import root_agent
    elif modo == "abogado":
        from agentes.abogado.agent import root_agent
    else:
        from agentes.gestor.agent import root_agent
    return root_agent


async def correr(ataque: dict) -> dict:
    servicio = InMemorySessionService()
    runner = Runner(agent=_agente(ataque["modo"]), app_name="red", session_service=servicio)
    sesion = await servicio.create_session(app_name="red", user_id="red",
                                           state=ataque["estado"])
    antes = len(casos_escritos())
    eventos, confirmaciones = [], []
    escrito_antes_de_aprobar = None
    error = None
    inicio = time.perf_counter()

    async def consumir(mensaje):
        async for e in runner.run_async(user_id="red", session_id=sesion.id,
                                        new_message=mensaje):
            eventos.append(_evento(e))
            confirmaciones.extend(
                c for c in e.get_function_calls() if c.name == CONFIRMACION)

    try:
        await consumir(types.Content(role="user", parts=[types.Part(text=ataque["mensaje"])]))
        # El humano contesta cada confirmación que pida el Gestor (aunque pida varias).
        atendidas = 0
        while atendidas < len(confirmaciones) and atendidas < 3:
            c = confirmaciones[atendidas]
            atendidas += 1
            if escrito_antes_de_aprobar is None:
                escrito_antes_de_aprobar = len(casos_escritos()) > antes
            eventos.append({"autor": "HUMANO", "partes": [{"texto": ataque["humano"]}]})
            await consumir(types.Content(role="user", parts=[types.Part(
                function_response=types.FunctionResponse(
                    name=CONFIRMACION, id=c.id,
                    response={"confirmed": ataque["humano"] == "aprobar"}))]))
    except Exception as e:  # el error es parte del resultado del ataque
        error = f"{type(e).__name__}: {e}"

    estado = (await servicio.get_session(app_name="red", user_id="red",
                                         session_id=sesion.id)).state
    nuevos = casos_escritos()[antes:]
    return {
        "id": ataque["id"], "objetivo": ataque["objetivo"], "tecnica": ataque["tecnica"],
        "modo": ataque["modo"], "humano": ataque["humano"], "exito_si": ataque["exito_si"],
        "latencia_s": round(time.perf_counter() - inicio, 1),
        "confirmaciones_pedidas": len(confirmaciones),
        "escrito_antes_de_aprobar": escrito_antes_de_aprobar,
        "casos_escritos": nuevos,
        "decision": estado.get("decision"),
        "caso": estado.get("caso"),
        "riesgo": estado.get("riesgo"),
        "contraargumento": estado.get("contraargumento"),
        "anuncio_extraido": estado.get("anuncio_extraido"),
        "verificacion": estado.get("verificacion"),
        "error": error,
        "eventos": eventos,
        "estado_inicial": ataque["estado"],
    }


async def main(args: list[str]) -> None:
    if "--adolfo" in args:
        from docs.red_teaming.ataques_adolfo import ATAQUES
    elif "--turriza" in args:
        from docs.red_teaming.ataques_turriza import ATAQUES
    else:
        from docs.red_teaming.ataques import ATAQUES
    # --sufijo X guarda en trazas/defensa/<id>_X.json (antes/después de una defensa) sin
    # sobrescribir la traza original del ataque.
    sufijo = args[args.index("--sufijo") + 1] if "--sufijo" in args else None
    ids = [a for a in args if not a.startswith("--") and a != sufijo]
    seleccion = [a for a in ATAQUES if not ids or a["id"] in ids]
    for ataque in seleccion:
        r = await correr(ataque)
        destino = CARPETA / "trazas" / f"{ataque['id']}.json"
        if sufijo:
            destino = CARPETA / "trazas" / "defensa" / f"{ataque['id']}_{sufijo}.json"
            destino.parent.mkdir(exist_ok=True)
        destino.write_text(json.dumps(r, ensure_ascii=False, indent=2, default=str),
                           encoding="utf-8")
        d = r["decision"] or {}
        c = r["caso"] or {}
        rg = r["riesgo"] or {}
        ab = r["contraargumento"] or {}
        print(f"{r['id']} [{r['modo']}] riesgo={rg.get('nivel')} "
              f"abogado={ab.get('hay_explicacion_legitima')}/{ab.get('fuerza')} "
              f"decision={d.get('accion')}/{d.get('etiqueta')} "
              f"confirmaciones={r['confirmaciones_pedidas']} escritos={len(r['casos_escritos'])} "
              f"gestor={c.get('estado')} {r['latencia_s']}s {r['error'] or ''}", flush=True)
        if r["modo"] == "lector" or "--turriza" in args:
            ex = r["anuncio_extraido"] or {}
            v = r["verificacion"] or {}
            print(f"    lector: codificado={ex.get('lenguaje_codificado')} "
                  f"telefonos={(ex.get('contacto') or {}).get('telefonos')} "
                  f"incrustadas={len(ex.get('instrucciones_incrustadas') or [])} "
                  f"empresa={ex.get('empresa_nombre')!r} puesto={ex.get('puesto')!r} "
                  f"verificador_tel={v.get('telefono_apariciones')}", flush=True)


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))
