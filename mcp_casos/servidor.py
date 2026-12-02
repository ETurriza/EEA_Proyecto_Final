"""Servidor MCP de la tabla de casos. Dueño: Eduardo Turriza.

Expone las funciones de operaciones.py como herramientas MCP, sin reescribirlas
(como el servidor_mcp.py del Lab 7). Usa el SDK oficial `mcp` 2.x, donde la clase
se llama MCPServer (en la 1.x se llamaba FastMCP).

Dos modos, para separar permisos:
    python -m mcp_casos.servidor --solo-lectura   # Verificador: solo buscar
    python -m mcp_casos.servidor                  # Gestor: también registrar_caso

En modo solo lectura la herramienta de escritura no existe en el servidor, aunque
el agente se configure mal o alguien lo engañe.

Habla con el cliente por la salida estándar (stdio): no usar print(); para
depurar, imprimir en sys.stderr.
"""

import argparse

from mcp.server import MCPServer

from mcp_casos import operaciones

INSTRUCCIONES = """\
Casos de una unidad de policía cibernética que revisa ofertas de empleo que podrían
ser reclutamiento del crimen organizado. Cada caso es una decisión ya tomada sobre un
anuncio: pedir su baja, emitir una alerta, descartarlo o mandarlo a revisión humana.

Usa buscar_telefono para saber si un número ya apareció en otros casos o anuncios: un
mismo teléfono en ofertas de cuentas distintas es una señal de que son la misma red.
Usa buscar_caso para ver el detalle de un caso.
registrar_caso escribe en la base: solo se usa después de que un analista aprobó la acción.
"""


def crear_servidor(solo_lectura: bool = False) -> MCPServer:
    servidor = MCPServer(name="casos", instructions=INSTRUCCIONES)
    servidor.add_tool(operaciones.buscar_telefono)
    servidor.add_tool(operaciones.buscar_caso)
    if not solo_lectura:
        servidor.add_tool(operaciones.registrar_caso)
    return servidor


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Servidor MCP de casos.")
    parser.add_argument(
        "--solo-lectura", action="store_true", help="No expone registrar_caso."
    )
    args = parser.parse_args()
    crear_servidor(solo_lectura=args.solo_lectura).run()
