"""Paquete de evaluación del agente analista para `adk eval` (ver evals/adk/LEEME.md).

root_agent = agentes.analista.agent.root_agent (sin cambios) → emitir_salida.
"""

from evals.adk.envoltura import envolver

root_agent = envolver("analista")
