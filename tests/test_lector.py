"""Pruebas del nodo de código del Lector (no llaman al modelo)."""

import os

os.environ.setdefault("MODELO", "modelo-de-prueba")  # comun.modelo lo lee al construir el agente

from agentes.lector.agent import completar_telefonos  # noqa: E402
from comun.contratos import AnuncioExtraido, Contacto  # noqa: E402


def _extraido(telefonos: list[str]) -> AnuncioExtraido:
    return AnuncioExtraido(
        contacto=Contacto(telefonos=telefonos, solo_whatsapp=True),
        informacion_insuficiente=False,
    )


def test_agrega_telefonos_que_el_modelo_omitio():
    texto = "Informes al 33 1234 5678 o al (55) 8765-4321"
    resultado = completar_telefonos(_extraido(["3312345678"]), texto)
    assert resultado.contacto.telefonos == ["3312345678", "5587654321"]


def test_normaliza_y_descarta_lo_que_no_es_telefono():
    resultado = completar_telefonos(_extraido(["+52 1 33 1234 5678", "12345", "3312345678"]), "")
    assert resultado.contacto.telefonos == ["3312345678"]



def test_descarta_telefonos_del_modelo_que_no_estan_en_el_texto():
    texto = "Solo WhatsApp 00 3310 0001"
    resultado = completar_telefonos(_extraido(["3310000100", "0033100001"]), texto)
    assert resultado.contacto.telefonos == ["0033100001"]


def test_no_toca_los_demas_campos():
    original = _extraido([])
    resultado = completar_telefonos(original, "wa.me/523312345678")
    assert resultado.contacto.solo_whatsapp is True
    assert resultado.informacion_insuficiente is False
    assert original.contacto.telefonos == []  # no modifica el original
