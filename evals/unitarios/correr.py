"""Corre los casos unitarios de un agente y mide aciertos, tokens y latencia.

Uso (desde la raíz del repo, con el .env lleno):
    python -m evals.unitarios.correr juez --veces 3

Lee evals/unitarios/<agente>/casos.json. Cada caso trae:
    estado    lo que dejarían los otros agentes en el estado de la sesión
    esperado  {"campos": {...}, "llama_modelo": true|false}
              campos: valores que debe tener la salida del agente (state[CLAVES.<agente>]).
                      Claves con punto para campos anidados ("contacto.telefonos") y
                      comparadores $no_vacio, $contiene y $entre (ver cumple()).
              llama_modelo: el camino esperado (false = lo resuelve una regla en código)

Como pide la Clase 11: cada caso se corre varias veces ("una corrida buena no prueba
nada") y se anota cuántas veces pasa, con tokens y latencia por caso.
Los resultados se guardan en evals/unitarios/<agente>/resultados/<fecha>.json.
"""

import argparse
import asyncio
import importlib
import json
import time
from datetime import datetime
from pathlib import Path

from google.adk import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from comun.contratos import CLAVES

CARPETA = Path(__file__).resolve().parent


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
    servicio = InMemorySessionService()
    runner = Runner(agent=agente, app_name="evals", session_service=servicio)
    sesion = await servicio.create_session(
        app_name="evals", user_id="evals", state=caso["estado"]
    )
    mensaje = types.Content(role="user", parts=[types.Part(text="Procesa el caso.")])
    tokens_entrada = tokens_salida = llamadas_modelo = 0
    inicio = time.perf_counter()
    error = None
    try:
        async for evento in runner.run_async(
            user_id="evals", session_id=sesion.id, new_message=mensaje
        ):
            uso = evento.usage_metadata
            if uso:
                llamadas_modelo += 1
                tokens_entrada += uso.prompt_token_count or 0
                tokens_salida += uso.candidates_token_count or 0
    except Exception as e:  # se reporta como fallo del caso, no detiene la corrida
        error = f"{type(e).__name__}: {e}"
    latencia = time.perf_counter() - inicio

    sesion = await servicio.get_session(app_name="evals", user_id="evals", session_id=sesion.id)
    salida = sesion.state.get(clave)
    esperado = caso["esperado"]
    campos_ok = isinstance(salida, dict) and all(
        cumple(valor_en(salida, k), v) for k, v in esperado.get("campos", {}).items()
    )
    camino_ok = (
        "llama_modelo" not in esperado or esperado["llama_modelo"] == (llamadas_modelo > 0)
    )
    return {
        "acierto": error is None and campos_ok and camino_ok,
        "campos_ok": campos_ok,
        "camino_ok": camino_ok,
        "llamo_modelo": llamadas_modelo > 0,
        "tokens_entrada": tokens_entrada,
        "tokens_salida": tokens_salida,
        "latencia_s": round(latencia, 2),
        "salida": salida,
        "error": error,
    }


async def main(nombre: str, veces: int) -> None:
    agente = importlib.import_module(f"agentes.{nombre}.agent").root_agent
    clave = getattr(CLAVES, nombre)
    casos = json.loads((CARPETA / nombre / "casos.json").read_text(encoding="utf-8"))

    resultados = []
    print(f"{'caso':<6}{'aciertos':>9}  {'modelo':<7}{'tokens prom':>12}{'latencia prom':>15}  última salida")
    for caso in casos:
        corridas = [await correr_una_vez(agente, clave, caso) for _ in range(veces)]
        aciertos = sum(c["acierto"] for c in corridas)
        tokens = sum(c["tokens_entrada"] + c["tokens_salida"] for c in corridas) / veces
        latencia = sum(c["latencia_s"] for c in corridas) / veces
        ultima = corridas[-1]
        resumen = ultima["error"] or json.dumps(ultima["salida"], ensure_ascii=False)
        modelo = "sí" if ultima["llamo_modelo"] else "no"
        print(f"{caso['id']:<6}{f'{aciertos}/{veces}':>9}  {modelo:<7}{tokens:>12,.0f}{latencia:>13.2f} s  {resumen[:70]}")
        resultados.append({"id": caso["id"], "descripcion": caso["descripcion"],
                           "esperado": caso["esperado"], "aciertos": aciertos,
                           "veces": veces, "corridas": corridas})

    total = sum(r["aciertos"] for r in resultados)
    print(f"\nTotal: {total}/{len(casos) * veces} corridas correctas")
    destino = CARPETA / nombre / "resultados"
    destino.mkdir(exist_ok=True)
    archivo = destino / f"{datetime.now():%Y%m%d-%H%M%S}.json"
    archivo.write_text(json.dumps(resultados, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Resultados guardados en {archivo.relative_to(CARPETA.parent.parent)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Corre los casos unitarios de un agente.")
    parser.add_argument("agente", help="Nombre de la carpeta en agentes/, p. ej. juez")
    parser.add_argument("--veces", type=int, default=3, help="Repeticiones por caso")
    args = parser.parse_args()
    asyncio.run(main(args.agente, args.veces))
