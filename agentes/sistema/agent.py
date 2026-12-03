"""Sistema completo: integración de los 6 agentes.

PROPUESTA (Eduardo Medina), para revisión de los 3 antes de integrarla a main. No modifica
los archivos de ningún agente: reutiliza sus workflows y nodos tal como están.

Flujo (graph workflow de ADK 2, Clase 10):

    entrada → lector_wf → tras_lector → ┬→ verificador_wf ┬→ unir → abogado_wf → aplicar_reglas
                                        └→ analista_wf  ──┘          (JoinNode)      │
                                                                                     │
                 ┌──────────────────────── ruta "regla" ──────────────────────────────┤
                 │                                                    ruta "juez" → juez
                 ▼                                                                    │
      solo_si_hay_accion ◄───────────────────────────────────────────────────────────┘
                 ├─ ruta "gestor" → gestor (registrar_caso con require_confirmation) → resumen
                 └─ ruta "sin_accion" → resumen

Por qué este patrón:
- Graph workflow y no SequentialAgent/ParallelAgent: en ADK 2.15 están obsoletos y el
  Juez y el Gestor ya son workflows con rutas condicionales.
- Paralelo Verificador ‖ Analista: no dependen uno del otro (uno consulta registros y
  casos, el otro el RAG). El JoinNode `unir` espera a los dos: sin él, el Abogado
  correría dos veces.
- El Lector, el Verificador, el Analista y el Abogado entran como sub-workflows completos
  (con sus nodos de código). El Juez y el Gestor entran por sus piezas (`aplicar_reglas` y
  `juez`; `solo_si_hay_accion` y `gestor`) para unir las rutas de los dos en un solo grafo.

Cuarentena (regla de diseño: solo el Lector ve el texto crudo):
Un LlmAgent con include_contents="none" recibe como turno de usuario la salida del nodo
anterior; si el nodo anterior no da salida, recibe el mensaje ORIGINAL de la invocación.
En `adk web` ese mensaje es el anuncio que pega el operador. Probado con un modelo falso:
sin los nodos neutros de abajo, el Juez veía el anuncio crudo. Por eso:
- `entrada` copia el mensaje a state["anuncio_crudo"] y da una salida neutra;
- `tras_lector` da una salida neutra antes del paralelo (la recibe el Verificador; el
  Analista y el Abogado ya tienen su propio nodo `preparar`);
- `aplicar_reglas` (Juez) y `solo_si_hay_accion` (Gestor) ya entregan su propia salida
  neutra, dentro de sus agentes. Antes se envolvían aquí; los envoltorios se quitaron.
Pendiente: mover la salida de `tras_lector` al propio Verificador.

Entrada:
- Desde `adk web`: se pega el anuncio como mensaje. Los metadatos quedan como
  {"canal": "patrullaje"} si no se dan.
- Desde código (evals/e2e/correr.py): state_delta con anuncio_crudo y metadatos.
"""

from google.adk import Context, Event, Workflow
from google.adk.workflow import JoinNode
from google.genai import types

from agentes.abogado.agent import root_agent as abogado_wf
from agentes.analista.agent import root_agent as analista_wf
from agentes.gestor.agent import gestor, solo_si_hay_accion
from agentes.juez.agent import aplicar_reglas, juez
from agentes.lector.agent import root_agent as lector_wf
from agentes.verificador.agent import root_agent as verificador_wf
from comun.contratos import CLAVES

MENSAJE_NEUTRO = "Procesa el anuncio con la evidencia del estado."


def entrada(ctx: Context, node_input):
    """Nodo de código: deja el anuncio en el estado y entrega un mensaje neutro."""
    cambios = {}
    if not ctx.state.get(CLAVES.anuncio_crudo):
        contenido = ctx.user_content
        texto = "".join(p.text or "" for p in (contenido.parts if contenido else []))
        cambios[CLAVES.anuncio_crudo] = texto
    if not ctx.state.get(CLAVES.metadatos):
        cambios[CLAVES.metadatos] = {"canal": "patrullaje"}
    return Event(state=cambios, output=MENSAJE_NEUTRO)


def tras_lector(ctx: Context, node_input):
    """Nodo de código: salida neutra para el Verificador (ver Cuarentena)."""
    return Event(output=MENSAJE_NEUTRO)


RESULTADOS = {
    "aprobado": "APROBADA por el analista. Caso {caso_id} registrado y solicitud enviada (simulado).",
    "rechazado": "RECHAZADA por el analista. No se registró el caso ni se envió la solicitud.",
    "error": (
        "ERROR: el analista aprobó, pero el registro falló. No se envió la solicitud; "
        "hay que revisarlo."
    ),
}


def resultado(decision: dict, caso: dict | None) -> str:
    """Lo que de verdad pasó, que no siempre es lo que recomendó el Juez."""
    if caso:
        plantilla = RESULTADOS.get(caso.get("estado"), "estado {estado}.")
        return plantilla.format(caso_id=caso.get("caso_id"), estado=caso.get("estado"))
    if decision.get("accion") == "revision_humana":
        return "Pasa a revisión humana. No se registró ni se envió nada."
    if decision.get("accion") in ("baja", "alerta"):
        return "El Gestor no terminó. No se registró el caso ni se envió la solicitud."
    return "Sin acción: no se pide baja ni alerta."


def resumir(estado: dict) -> str:
    """Texto final para el operador: la recomendación, el resultado y qué dijo cada agente."""
    riesgo = estado.get(CLAVES.analista) or {}
    contra = estado.get(CLAVES.abogado) or {}
    decision = estado.get(CLAVES.juez) or {}
    caso = estado.get(CLAVES.gestor)
    lineas = [
        f"**Recomendación del sistema:** {decision.get('accion')} "
        f"(etiqueta: {decision.get('etiqueta')})",
        f"**Resultado:** {resultado(decision, caso)}",
        "",
        f"- Analista: riesgo {riesgo.get('nivel')}, "
        f"{len(riesgo.get('senales') or [])} señales, {len(riesgo.get('citas') or [])} citas",
        f"- Abogado: explicación legítima {contra.get('hay_explicacion_legitima')} "
        f"(fuerza {contra.get('fuerza')})",
        f"- Juez: {decision.get('justificacion')}",
    ]
    return "\n".join(lineas)


def resumen(ctx: Context, node_input):
    """Nodo de código: muestra el resultado en `adk web`."""
    texto = resumir(ctx.state.to_dict() if hasattr(ctx.state, "to_dict") else dict(ctx.state))
    return Event(content=types.Content(role="model", parts=[types.Part(text=texto)]))


unir = JoinNode(name="unir")

root_agent = Workflow(
    name="sistema",
    edges=[
        ("START", entrada, lector_wf, tras_lector, (verificador_wf, analista_wf), unir,
         abogado_wf, aplicar_reglas),
        (aplicar_reglas, {"juez": juez, "regla": solo_si_hay_accion}),
        (juez, solo_si_hay_accion),
        (solo_si_hay_accion, {"gestor": gestor, "sin_accion": resumen}),
        (gestor, resumen),
    ],
)
