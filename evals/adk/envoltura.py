"""Paquete de agente para `adk eval`: el agente real más un nodo que emite su salida.

`adk eval` califica `final_response`, el último texto que emite la invocación. Los
workflows de los agentes solo escriben en el estado (sus nodos de código no emiten
contenido), así que `final_response` quedaría vacío o con el JSON crudo del LlmAgent, antes
de la validación en código. Por eso cada paquete de evals/adk/<agente>/ envuelve el
`root_agent` REAL (importado, no copiado) como sub-workflow y agrega al final `emitir_salida`,
un nodo de código que emite como texto el JSON de `state[CLAVES.<agente>]`: lo mismo que
revisa el runner propio (evals/unitarios/correr.py).

Sirve también para el Juez: cuando una regla decide, su rama termina en la ruta "regla" sin
destino, pero el sub-workflow se completa igual y `emitir_salida` corre después (probado en
tests/test_adk_eval.py).
"""

import importlib
import json

from google.adk import Context, Event, Workflow
from google.genai import types

from comun.contratos import CLAVES


def envolver(nombre: str) -> Workflow:
    """Workflow `eval_<nombre>`: root_agent de agentes/<nombre> → emitir_salida."""
    agente = importlib.import_module(f"agentes.{nombre}.agent").root_agent
    clave = getattr(CLAVES, nombre)

    def emitir_salida(ctx: Context, node_input):
        """Nodo de código, no LLM: emite la salida del agente para que ADK la califique."""
        texto = json.dumps(ctx.state.get(clave), ensure_ascii=False)
        return Event(content=types.Content(role="model", parts=[types.Part(text=texto)]))

    return Workflow(name=f"eval_{nombre}", edges=[("START", agente, emitir_salida)])
