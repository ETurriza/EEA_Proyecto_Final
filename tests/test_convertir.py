"""Pruebas de las funciones puras de los convertidores (no necesitan los archivos fuente)."""

import pytest

pytest.importorskip("pymupdf", reason="los convertidores usan el grupo opcional: uv sync --group datos")

from comun.empresas import normalizar_nombre  # noqa: E402
from scripts.convertir.periodico_cdmx import _anuncio, _edicion, _texto_celda
from scripts.convertir.rag import _unir_lineas
from scripts.convertir.seguridad import _municipio


@pytest.mark.parametrize(
    ("nombre", "esperado"),
    [
        ("Grupo IPS, S.A. de C.V.", "GRUPO IPS"),
        ("GRUPO IPS SA DE CV", "GRUPO IPS"),
        ("GRUPO 4-A, SEGU - JETT, S.A. DE C.V.", "GRUPO 4 A SEGU JETT"),
        ("Protección S. de R.L. de C.V.", "PROTECCION"),
        ("Asesores en Avalúos y Activos, S.C.", "ASESORES EN AVALUOS Y ACTIVOS"),
        ("CASA", "CASA"),
    ],
)
def test_normalizar_nombre(nombre: str, esperado: str):
    assert normalizar_nombre(nombre) == esperado


def test_edicion_del_periodico():
    assert _edicion("POE_2A_NOVIEMBRE_2026.pdf") == ("2026-11-16", "2026-11b")
    assert _edicion("POE_1A_JULIO_2026.pdf") == ("2026-07-01", "2026-07a")


def test_celda_une_renglones_y_corrige_ligaduras():
    assert _texto_celda("AUXILIAR\nDE ALMACÉN") == "AUXILIAR DE ALMACÉN"
    assert _texto_celda("Se defni e\nen entrevista") == "Se define en entrevista"


def test_anuncio_omite_campos_vacios():
    fila = {"ID": "21256688", "Puesto": "AUXILIAR", "Empresa": "San Ángel Inn",
            "Salario": "10,726", "Experiencia": "", "Horario": "9 a 18"}
    texto = _anuncio(fila, None)
    assert "Sueldo: $10,726 mensuales" in texto
    assert "Experiencia" not in texto and "Escolaridad" not in texto
    assert "ID 21256688" in texto


def test_municipio_desde_direccion_dgsp():
    assert _municipio("MONTES URALES 355-A, COL. LOMAS DE CHAPULTEPEC, MIGUEL HIDALGO, C.P. 11000") == "MIGUEL HIDALGO"
    assert _municipio("CALLE 5") is None


def test_unir_lineas_hasta_fin_de_oracion():
    bloques = ["México aún carece de", "políticas públicas y marco", "jurídico.", "Nuevo párrafo."]
    assert _unir_lineas(bloques) == [
        "México aún carece de políticas públicas y marco jurídico.",
        "Nuevo párrafo.",
    ]


def test_reparar_glotip():
    from scripts.convertir.rag import _mayuscula_intercalada, _reparar_glotip

    assert _reparar_glotip("7his region comprises of &anada\x0f 0exico") == "This region comprises of Canada, Mexico"
    assert _reparar_glotip("\x0bб per cent\x0c in вавв") == "(1 per cent) in 2022"
    assert _reparar_glotip("pre-pandemic") == "pre-pandemic"
    assert _mayuscula_intercalada("the maMority, subseTuent") == "the majority, subsequent"
