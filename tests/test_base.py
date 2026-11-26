"""Pruebas de la construcción de la base con un data/raw/ mínimo de prueba.

Los datos de aquí son inventados para probar el código; no son datos del proyecto.
"""

import json
import sqlite3
from pathlib import Path

import pytest

from comun import telefonos
from scripts.cargadores import ErrorDatos
from scripts.construir_base import construir


def _jsonl(ruta: Path, registros: list[dict]) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in registros), encoding="utf-8")


def _texto(ruta: Path, contenido: str) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(contenido, encoding="utf-8")


ANUNCIO = {"etiqueta": "trampa", "origen": "sintetico", "uso": "escala", "fuente": "prueba"}


@pytest.fixture
def raw(tmp_path: Path) -> Path:
    raw = tmp_path / "raw"
    _texto(
        raw / "senales.csv",
        "id,nombre,descripcion,categoria,fuente,url_fuente\n"
        "solo_whatsapp,Solo WhatsApp,Único contacto por mensaje,contacto,prueba,\n",
    )
    _jsonl(
        raw / "anuncios" / "prueba.jsonl",
        [
            {**ANUNCIO, "id": "a1", "texto": "Info al 33 1234 5678", "senales": ["solo_whatsapp"]},
            {**ANUNCIO, "id": "a2", "texto": "Escribe a wa.me/523312345678", "uso": "golden"},
            {**ANUNCIO, "id": "a3", "texto": "Vacante de almacén", "etiqueta": "legitimo",
             "origen": "real", "uso": "referencia", "telefonos": ["(55) 8765-4321"]},
        ],
    )
    _texto(
        raw / "empresas" / "prueba.csv",
        "id,nombre,rfc,domicilio,municipio,estado,actividad,telefono,fuente,clave_fuente\n"
        "e1,Almacenes Prueba,,Calle 1,Zapopan,Jalisco,5613,55-8765-4321,denue,X1\n",
    )
    _texto(
        raw / "rag" / "documentos.csv",
        "id,titulo,fuente,url_fuente,fecha,archivo\nd1,Doc prueba,prueba,,,d1.txt\n",
    )
    _texto(raw / "rag" / "textos" / "d1.txt", ("Párrafo uno.\n\n" + "x" * 1300 + "\n\nPárrafo tres."))
    _jsonl(
        raw / "casos_semilla.jsonl",
        [{"id": "c1", "creado_en": "2025-03-10T10:00:00", "etiqueta": "trampa",
          "accion": "baja", "estado": "aprobado", "telefonos": ["3312345678"]}],
    )
    return raw


def test_construye_y_relaciona_telefonos(raw: Path, tmp_path: Path):
    base = tmp_path / "base.sqlite"
    assert construir(base, raw) == []
    con = sqlite3.connect(base)
    # El mismo número aparece en dos anuncios y un caso previo
    filas = con.execute(
        "SELECT anuncio_id, caso_id FROM telefonos WHERE telefono = '3312345678' ORDER BY 1, 2"
    ).fetchall()
    assert filas == [(None, "c1"), ("a1", None), ("a2", None)]
    # El teléfono declarado a mano coincide con el de la empresa registrada
    assert con.execute("SELECT telefono FROM empresas").fetchone() == ("5587654321",)
    assert con.execute("SELECT telefono FROM telefonos WHERE anuncio_id = 'a3'").fetchone() == ("5587654321",)
    assert con.execute("SELECT count(*) FROM fragmentos").fetchone() == (3,)
    assert con.execute("SELECT es_semilla FROM casos").fetchone() == (1,)


def test_fuga_referencia_golden_falla(raw: Path, tmp_path: Path):
    _jsonl(
        raw / "anuncios" / "fuga.jsonl",
        [{**ANUNCIO, "id": "f1", "texto": "VACANTE de almacén!", "uso": "golden"}],
    )
    base = tmp_path / "base.sqlite"
    with pytest.raises(ValueError, match="Fuga"):
        construir(base, raw)
    assert not base.exists()


def test_senal_inexistente_falla(raw: Path, tmp_path: Path):
    _jsonl(raw / "anuncios" / "malo.jsonl", [{**ANUNCIO, "id": "m1", "texto": "x", "senales": ["no_existe"]}])
    with pytest.raises(ErrorDatos, match="malo.jsonl:1"):
        construir(tmp_path / "base.sqlite", raw)


def test_valor_fuera_de_vocabulario_falla(raw: Path, tmp_path: Path):
    _jsonl(raw / "anuncios" / "malo.jsonl", [{**ANUNCIO, "id": "m1", "texto": "x", "etiqueta": "fraude"}])
    with pytest.raises(ErrorDatos, match="CHECK"):
        construir(tmp_path / "base.sqlite", raw)


def test_base_vacia_se_construye(tmp_path: Path):
    assert construir(tmp_path / "base.sqlite", tmp_path / "raw_vacio") == []


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("Llama al 33 1234 5678", ["3312345678"]),
        ("(55) 1234-5678 o 656.123.4567", ["5512345678", "6561234567"]),
        ("+52 1 33 1234 5678", ["3312345678"]),
        ("wa.me/523312345678", ["3312345678"]),
        ("Pago de $5,000 semanales, edad 18 a 35", []),
        ("33 1234 5678 / 3312345678", ["3312345678"]),
    ],
)
def test_extraer_telefonos(texto: str, esperado: list[str]):
    assert telefonos.extraer(texto) == esperado
