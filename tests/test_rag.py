"""Pruebas de comun/rag.py (búsqueda FTS5) sobre una base mínima construida en tmp.

Los datos de aquí son inventados para probar el código; no son datos del proyecto.
"""

import json
from pathlib import Path

import pytest

from comun import rag
from scripts.construir_base import construir


def _escribir(ruta: Path, contenido: str) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(contenido, encoding="utf-8")


def _anuncio(id_: str, texto: str, etiqueta: str, uso: str, origen: str = "real") -> dict:
    return {"id": id_, "texto": texto, "etiqueta": etiqueta, "origen": origen,
            "uso": uso, "fuente": "prueba"}


@pytest.fixture
def base(tmp_path: Path, monkeypatch) -> Path:
    raw = tmp_path / "raw"
    _escribir(
        raw / "senales.csv",
        "id,nombre,descripcion,categoria,fuente,url_fuente\n"
        "cita_central,Cita en central,Citan en la central de autobuses,lugar,doc1,\n"
        "jerga,Jerga,Usa jale o plebada,lenguaje,doc1,\n",
    )
    anuncios = [
        _anuncio("L1", "Guardia de seguridad con cartilla y examen toxicológico", "legitimo", "escala"),
        _anuncio("L2", "Guardia de seguridad, turno nocturno", "legitimo", "golden"),
        _anuncio("T1", "Guardia sin experiencia, cita en la central", "trampa", "referencia"),
        # Sintético (scripts/generar_sinteticos.py): no es prueba de que una oferta existe.
        _anuncio("S1", "Guardia de seguridad con cartilla", "legitimo", "escala", "sintetico"),
        # Copia golden de una vacante "del periódico": el original (L3) tampoco debe salir.
        _anuncio("L3", "Chofer repartidor con licencia tipo B", "legitimo", "escala"),
        _anuncio("G3", "CHOFER repartidor, con licencia tipo B.", "legitimo", "golden"),
    ]
    _escribir(raw / "anuncios" / "prueba.jsonl",
              "\n".join(json.dumps(a, ensure_ascii=False) for a in anuncios))
    _escribir(raw / "rag" / "documentos.csv",
              "id,titulo,fuente,url_fuente,fecha,archivo\ndoc1,Documento,Prueba,,,doc1.txt\n"
              "doc2,Nota,Prueba,,,doc2.txt\n")
    _escribir(raw / "rag" / "textos" / "doc1.txt",
              "Los jóvenes eran citados en la central de autobuses.\n\n"
              "Otro párrafo sobre hospedaje y comida.")
    _escribir(raw / "rag" / "textos" / "doc2.txt",
              "La nota cita el anuncio: «GUARDIA de seguridad,   turno nocturno». Era reclutamiento.")
    ruta = tmp_path / "base.sqlite"
    construir(ruta, raw)
    monkeypatch.setenv("CASOS_DB", str(ruta))
    return ruta


def test_consulta_fts_quita_sintaxis_y_palabras_vacias():
    assert rag.consulta_fts('"); DROP NEAR(*') == '"drop"* OR "near"*'
    assert rag.consulta_fts("de la y") is None
    assert rag.consulta_fts("Jóvenes AUTOBÚS") == '"jovenes"* OR "autobus"*'


def test_buscar_fragmentos_sin_acentos_y_con_prefijo(base):
    resultados = rag.buscar_fragmentos("jovenes autobus")
    assert resultados and resultados[0]["documento_id"] == "doc1"
    assert "central de autobuses" in resultados[0]["texto"]


def test_buscar_anuncios_filtra_etiqueta_y_nunca_golden(base):
    ids = {a["id"] for a in rag.buscar_anuncios("guardia seguridad")}
    assert ids == {"L1"}  # L2 es golden (anti-fuga), T1 es trampa y S1 es sintético
    assert {a["id"] for a in rag.buscar_anuncios("guardia", etiqueta="trampa")} == {"T1"}
    assert rag.buscar_anuncios("chofer licencia") == []  # L3 es el original de un golden


def test_listar_senales_e_ids_validos(base):
    assert [s["id"] for s in rag.listar_senales("lugar")] == ["cita_central"]
    assert rag.ids_validos("senales") == {"cita_central", "jerga"}
    assert rag.ids_validos("documentos_rag") == {"doc1", "doc2"}
    with pytest.raises(ValueError):
        rag.ids_validos("casos")


def test_la_base_se_abre_solo_lectura(base):
    import sqlite3

    with pytest.raises(sqlite3.OperationalError):
        rag.conectar().execute("DELETE FROM senales")


def test_buscar_fragmentos_excluye_fragmentos_con_texto_golden(base):
    # doc2 cita el anuncio golden L2 (con otra puntuación y mayúsculas): no se devuelve.
    assert rag.buscar_fragmentos("turno nocturno reclutamiento") == []
    assert [f["documento_id"] for f in rag.buscar_fragmentos("central autobuses")] == ["doc1"]
