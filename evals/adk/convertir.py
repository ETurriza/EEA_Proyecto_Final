"""Genera los evalsets de `adk eval` desde los casos unitarios (una sola fuente de casos).

Uso (desde la raíz del repo; no necesita el grupo eval ni el .env):
    uv run python -m evals.adk.convertir                 # analista, abogado y juez
    uv run python -m evals.adk.convertir juez            # solo uno

Lee evals/unitarios/<agente>/casos.json y escribe evals/adk/<agente>/<agente>.evalset.json
(formato EvalSet de ADK, JSON simple: no importa nada de google.adk.evaluation).

Cada caso se vuelve un eval_case con una sola invocación:
    session_input.state       el `estado` del caso (lo que dejarían los otros agentes)
    user_content              "Procesa el caso." (el mismo mensaje que usa el runner propio)
    final_response esperado   JSON {"campos": ..., "llama_modelo": ...} con la parte de
                              `esperado` que revisan las métricas de evals/adk/metrica.py

Si edita casos.json, vuelva a correr este script antes de `adk eval`.
"""

import json
import sys
from pathlib import Path

CARPETA = Path(__file__).resolve().parent
UNITARIOS = CARPETA.parent / "unitarios"

AGENTES = ("analista", "abogado", "juez")
MENSAJE = "Procesa el caso."
USUARIO = "evals"


def evalset(nombre: str, casos: list[dict]) -> dict:
    """El EvalSet (como dict) de un agente. `app_name` = nombre de la carpeta del paquete,
    que es el que usa `adk eval`."""
    eval_cases = []
    for caso in casos:
        esperado = caso.get("esperado", {})
        spec = {k: esperado[k] for k in ("campos", "llama_modelo") if k in esperado}
        eval_cases.append({
            "eval_id": caso["id"],
            "conversation": [{
                "invocation_id": f"{caso['id']}-1",
                "user_content": {"role": "user", "parts": [{"text": MENSAJE}]},
                "final_response": {
                    "role": "model",
                    "parts": [{"text": json.dumps(spec, ensure_ascii=False)}],
                },
            }],
            "session_input": {"app_name": nombre, "user_id": USUARIO, "state": caso["estado"]},
        })
    return {
        "eval_set_id": f"{nombre}_unitarios",
        "name": f"Casos unitarios del agente {nombre}",
        "description": f"Generado por evals/adk/convertir.py desde evals/unitarios/{nombre}/casos.json",
        "eval_cases": eval_cases,
    }


def convertir(nombre: str, destino: Path = CARPETA) -> Path:
    casos = json.loads((UNITARIOS / nombre / "casos.json").read_text(encoding="utf-8"))
    archivo = destino / nombre / f"{nombre}.evalset.json"
    archivo.parent.mkdir(parents=True, exist_ok=True)
    archivo.write_text(
        json.dumps(evalset(nombre, casos), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return archivo


if __name__ == "__main__":
    for nombre in sys.argv[1:] or AGENTES:
        archivo = convertir(nombre)
        print(f"{archivo.relative_to(CARPETA.parent.parent)}")
