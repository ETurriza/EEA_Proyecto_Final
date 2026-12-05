"""Paquete de evaluación del agente abogado para `adk eval` (ver evals/adk/LEEME.md).

root_agent = agentes.abogado.agent.root_agent (sin cambios) → emitir_salida.
"""

from evals.adk.envoltura import envolver

root_agent = envolver("abogado")
