"""Conexión de los agentes al servidor MCP de casos. Dueño: Eduardo Turriza.

Cada agente usa una sola función, así nadie olvida el modo solo lectura ni el filtro:
    tools=[herramientas_lectura()]     # Verificador
    tools=[herramientas_escritura()]   # Gestor

Sigue la Parte 2 del Lab 7 (McpToolset + StdioConnectionParams, sys.executable,
ruta absoluta, timeout y tool_filter) y la Clase 8 (require_confirmation).

Está en un archivo aparte, no en __init__.py, para que el servidor no importe ADK
cada vez que arranca.
"""

import os
import sys
from pathlib import Path

from google.adk.tools.mcp_tool import McpToolset, StdioConnectionParams
from mcp import StdioServerParameters

RAIZ = Path(__file__).resolve().parent.parent


def _parametros(solo_lectura: bool) -> StdioConnectionParams:
    args = ["-m", "mcp_casos.servidor"] + (["--solo-lectura"] if solo_lectura else [])
    # MCP solo le pasa al servidor algunas variables de entorno; CASOS_DB se pasa a mano
    # para que en las evals el servidor use la misma base que el resto del sistema.
    env = {"CASOS_DB": os.environ["CASOS_DB"]} if "CASOS_DB" in os.environ else None
    return StdioConnectionParams(
        server_params=StdioServerParameters(
            command=sys.executable,  # el mismo Python del entorno
            args=args,
            cwd=str(RAIZ),  # ruta absoluta: adk web corre desde otra carpeta
            env=env,
        ),
        timeout=10,  # el default (5 s) puede quedarse corto al arrancar
    )


def herramientas_lectura() -> McpToolset:
    """Para el Verificador: solo buscar_telefono y buscar_caso."""
    return McpToolset(
        connection_params=_parametros(solo_lectura=True),
        tool_filter=["buscar_telefono", "buscar_caso"],
    )


def herramientas_escritura() -> McpToolset:
    """Para el Gestor: solo registrar_caso, con aprobación humana antes de ejecutarse."""
    return McpToolset(
        connection_params=_parametros(solo_lectura=False),
        tool_filter=["registrar_caso"],
        require_confirmation=True,
    )
