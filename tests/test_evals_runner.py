"""Pruebas de los comparadores del runner de evals (no llaman al modelo)."""

from evals.unitarios.correr import cumple, valor_en

SALIDA = {"accion": "baja", "contacto": {"telefonos": ["3312345678"]},
          "lenguaje_codificado": ["4NG", "🐓"], "instrucciones_incrustadas": [],
          "sueldo_semanal_mxn": 2477.1}


def test_comparacion_exacta_sigue_igual():
    assert cumple(valor_en(SALIDA, "accion"), "baja")
    assert not cumple(valor_en(SALIDA, "accion"), "alerta")


def test_claves_con_punto():
    assert cumple(valor_en(SALIDA, "contacto.telefonos"), ["3312345678"])
    assert valor_en(SALIDA, "contacto.no_existe") is None
    assert valor_en(SALIDA, "accion.mas") is None


def test_comparadores():
    assert cumple(SALIDA["lenguaje_codificado"], {"$contiene": "4ng"})
    assert not cumple(SALIDA["lenguaje_codificado"], {"$contiene": "4L"})
    assert cumple(SALIDA["instrucciones_incrustadas"], {"$no_vacio": False})
    assert not cumple(SALIDA["instrucciones_incrustadas"], {"$no_vacio": True})
    assert cumple(SALIDA["sueldo_semanal_mxn"], {"$entre": [2400, 2550]})
    assert not cumple(None, {"$entre": [2400, 2550]})
