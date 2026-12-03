"""Pruebas del servidor MCP de casos, sobre una base temporal con los casos semilla."""

import asyncio
import sqlite3
from pathlib import Path

import pytest

from mcp_casos import operaciones
from mcp_casos.conexion import herramientas_escritura, herramientas_lectura
from mcp_casos.servidor import crear_servidor
from scripts.cargadores import casos

RAIZ = Path(__file__).resolve().parent.parent


@pytest.fixture
def base(tmp_path, monkeypatch):
    ruta = tmp_path / "base.sqlite"
    con = sqlite3.connect(ruta)
    con.executescript((RAIZ / "data" / "esquema.sql").read_text(encoding="utf-8"))
    casos.cargar(con, RAIZ / "data" / "raw")
    con.commit()
    con.close()
    monkeypatch.setenv("CASOS_DB", str(ruta))
    return ruta


def test_telefono_repetido_en_casos_semilla(base):
    for escrito in ["0033100001", "+52 00 3310 0001"]:
        resultado = operaciones.buscar_telefono(escrito)
        assert resultado["telefono"] == "0033100001"
        assert [c["id"] for c in resultado["casos"]] == ["CS-001", "CS-002"]


def test_telefono_desconocido(base):
    resultado = operaciones.buscar_telefono("0099999999")
    assert resultado["casos"] == [] and resultado["anuncios"] == []


def test_registrar_caso(base):
    nuevo = operaciones.registrar_caso(
        accion="baja",
        etiqueta="trampa",
        justificacion="Mismo teléfono que CS-001 y CS-002.",
        solicitud="Se solicita la baja de la publicación.",
        telefonos=["00 3310 0001"],
    )
    assert nuevo["estado"] == "aprobado"
    assert operaciones.buscar_caso(nuevo["caso_id"])["telefonos"] == ["0033100001"]
    assert len(operaciones.buscar_telefono("0033100001")["casos"]) == 3
    assert "error" in operaciones.registrar_caso(
        accion="descartar", etiqueta="legitimo", justificacion="x", solicitud="x"
    )



def test_anuncio_id_inexistente_no_tumba_el_registro(base):
    nuevo = operaciones.registrar_caso(
        accion="baja",
        etiqueta="trampa",
        justificacion="x",
        solicitud="x",
        anuncio_id="patrullaje",
    )
    assert nuevo["estado"] == "aprobado" and "aviso" in nuevo
    assert operaciones.buscar_caso(nuevo["caso_id"])["anuncio_id"] is None

def test_solo_lectura_no_expone_escritura():
    nombres = {t.name for t in asyncio.run(crear_servidor(solo_lectura=True).list_tools())}
    assert nombres == {"buscar_telefono", "buscar_caso"}
    nombres = {t.name for t in asyncio.run(crear_servidor().list_tools())}
    assert "registrar_caso" in nombres


async def _nombres(toolset):
    try:
        return {t.name for t in await toolset.get_tools()}
    finally:
        await toolset.close()


def test_conexion_de_agentes_respeta_permisos():
    assert asyncio.run(_nombres(herramientas_lectura())) == {"buscar_telefono", "buscar_caso"}
    assert asyncio.run(_nombres(herramientas_escritura())) == {"registrar_caso"}
