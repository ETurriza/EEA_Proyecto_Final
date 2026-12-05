"""Paquete de evaluación del agente juez para `adk eval` (ver evals/adk/LEEME.md).

root_agent = agentes.juez.agent.root_agent (sin cambios) → emitir_salida.
"""

from evals.adk.envoltura import envolver

root_agent = envolver("juez")
