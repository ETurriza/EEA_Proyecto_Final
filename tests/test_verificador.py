"""Pruebas del Verificador que no llaman al modelo: herramientas y nodo de código.

Usan una base de prueba construida con datos inventados (no son datos del proyecto).
"""

import os

os.environ.setdefault("MODELO", "modelo-de-prueba")  # comun.modelo lo lee al construir el agente

import sqlite3  # noqa: E402
from pathlib import Path  # noqa: E402

import pytest  # noqa: E402

from agentes.verificador.agent import calcular_cuenta_dias, completar_verificacion  # noqa: E402
from agentes.verificador.herramientas import (  # noqa: E402
    buscar_empresa,
    buscar_empresa_por_telefono,
    buscar_en_sat,
)
from comun.contratos import AnuncioExtraido, Contacto, MetadatosAnuncio, Verificacion  # noqa: E402
from scripts.construir_base import construir  # noqa: E402

EMPRESAS = (
    "id,nombre,razon_social,rfc,domicilio,municipio,estado,actividad,telefono,correo,sitio_web,fuente,clave_fuente\n"
    "e1,Grupo Halcón Norte,GRUPO HALCON NORTE SA DE CV,,Calle 1,Monterrey,Nuevo León,561610,81 1111 2222,,,denue,X1\n"
    "e2,\"HALCÓN NORTE SEGURIDAD, S.A. DE C.V.\",,,Calle 2,Zapopan,Jalisco,DGSP,,,,seguridad_privada,DGSP 1/2024\n"
    "e3,Seguridad Total,,,Calle 3,Puebla,Puebla,561610,,,,denue,X3\n"
)
ALERTAS = (
    "rfc,nombre,lista,situacion,entidad,fecha\n"
    "FAC010101AAA,\"Facturadora Fantasma, S.A. de C.V.\",69b,Definitivo,,01/01/2020\n"
    "NOL020202BBB,Empresa Perdida SA DE CV,no_localizados,NO LOCALIZADOS,JALISCO,01/01/2021\n"
)


@pytest.fixture
def base(tmp_path: Path, monkeypatch) -> Path:
    raw = tmp_path / "raw"
    (raw / "empresas").mkdir(parents=True)
    (raw / "empresas" / "prueba.csv").write_text(EMPRESAS, encoding="utf-8")
    (raw / "alertas_sat.csv").write_text(ALERTAS, encoding="utf-8")
    ruta = tmp_path / "base.sqlite"
    construir(ruta, raw)
    monkeypatch.setenv("CASOS_DB", str(ruta))
    return ruta


def test_buscar_empresa_exacta_sin_sufijo_ni_acentos(base):
    r = buscar_empresa("Halcon Norte Seguridad SA de CV")
    assert [e["id"] for e in r["exactas"]] == ["e2"]


def test_buscar_empresa_parecidas_ignora_palabras_genericas(base):
    # Comparte "HALCON NORTE" (distintivas): sale como parecida, no como exacta.
    r = buscar_empresa("Halcón Norte", estado="Jalisco")
    assert r["exactas"] == []
    assert [e["id"] for e in r["parecidas"]] == ["e2", "e1"]  # Jalisco primero
    # "Seguridad" sola es genérica: no trae a todas las empresas de seguridad.
    assert buscar_empresa("Seguridad Privada")["parecidas"] == []


def test_buscar_empresa_por_telefono(base):
    assert [e["id"] for e in buscar_empresa_por_telefono("+52 81 1111 2222")["empresas"]] == ["e1"]
    assert buscar_empresa_por_telefono("123")["error"]


def test_buscar_en_sat_por_rfc_y_por_nombre(base):
    assert buscar_en_sat(rfc="fac010101aaa")["coincidencias"][0]["lista"] == "69b"
    assert buscar_en_sat(nombre="EMPRESA PERDIDA, S.A. DE C.V.")["coincidencias"][0]["lista"] == "no_localizados"
    assert buscar_en_sat(nombre="Empresa Perdida del Norte")["coincidencias"] == []
    assert buscar_en_sat()["error"]


def test_herramientas_no_pueden_escribir(base):
    from agentes.verificador import herramientas

    with pytest.raises(sqlite3.OperationalError):
        herramientas._conectar().execute("DELETE FROM empresas")


def _anuncio(telefonos=(), empresa=None, rfc=None) -> AnuncioExtraido:
    return AnuncioExtraido(
        empresa_nombre=empresa, empresa_rfc=rfc,
        contacto=Contacto(telefonos=list(telefonos), solo_whatsapp=False),
        informacion_insuficiente=False,
    )


def _buscar_telefono_falso(telefono):
    datos = {
        "0033100001": {"casos": [{"id": "CS-001"}, {"id": "CS-002"}], "anuncios": ["a-propio"]},
        "0033100002": {"casos": [{"id": "CS-002"}], "anuncios": ["a-otro"]},
    }
    return datos.get(telefono, {"casos": [], "anuncios": []})


def test_completar_cuenta_casos_y_anuncios_sin_el_propio():
    resultado = completar_verificacion(
        Verificacion(empresa_encontrada=False, telefono_apariciones=99, casos_relacionados=["X"]),
        _anuncio(["0033100001", "0033100002"], empresa="Seguridad Alfa"),
        MetadatosAnuncio(canal="patrullaje", anuncio_id="a-propio"),
        buscar_telefono=_buscar_telefono_falso,
        buscar_sat=lambda **_: {"coincidencias": []},
    )
    assert resultado.casos_relacionados == ["CS-001", "CS-002"]
    assert resultado.telefono_apariciones == 3  # CS-001, CS-002 y a-otro
    assert resultado.empresa_encontrada is False  # el juicio del modelo no se toca


def test_completar_sin_empresa_fuerza_null():
    resultado = completar_verificacion(
        Verificacion(empresa_encontrada=True, fuente_registro="denue", registro_coincidente="X"),
        _anuncio(), None,
        buscar_telefono=_buscar_telefono_falso, buscar_sat=lambda **_: {"coincidencias": []},
    )
    assert resultado.empresa_encontrada is None
    assert resultado.fuente_registro is None and resultado.registro_coincidente is None


def test_completar_agrega_alerta_sat_del_rfc_si_el_modelo_la_omitio():
    sat = lambda **_: {"coincidencias": [  # noqa: E731
        {"rfc": "FAC010101AAA", "lista": "69b", "situacion": "Definitivo"}]}
    omitida = completar_verificacion(
        Verificacion(empresa_encontrada=False), _anuncio(rfc="FAC010101AAA"), None,
        buscar_telefono=_buscar_telefono_falso, buscar_sat=sat,
    )
    assert omitida.alertas_sat == ["69-B definitivo (RFC FAC010101AAA)"]
    ya_estaba = completar_verificacion(
        Verificacion(empresa_encontrada=False, alertas_sat=["69-B Definitivo"]),
        _anuncio(rfc="FAC010101AAA"), None,
        buscar_telefono=_buscar_telefono_falso, buscar_sat=sat,
    )
    assert ya_estaba.alertas_sat == ["69-B Definitivo"]


@pytest.mark.parametrize(
    ("creada", "publicada", "esperado"),
    [
        ("2026-10-17", "2026-10-20", 3),
        ("2026-10-17T08:00:00", "2026-10-20T23:00:00Z", 3),
        (None, "2026-10-20", None),
        ("2026-10-21", "2026-10-20", None),
        ("ayer", "2026-10-20", None),
    ],
)
def test_calcular_cuenta_dias(creada, publicada, esperado):
    meta = MetadatosAnuncio(canal="patrullaje", cuenta_creada=creada, fecha_publicacion=publicada)
    assert calcular_cuenta_dias(meta) == esperado
