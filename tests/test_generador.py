"""Pruebas del generador de anuncios sintéticos (sin llamar al modelo)."""

import sqlite3
from collections import Counter

import pytest

from comun import rag
from scripts import generar_sinteticos as gen


@pytest.mark.skipif(not rag.RUTA_BASE.exists(), reason="requiere data/base.sqlite")
def test_fichas_reproducibles_con_proporciones_y_telefonos_ficticios():
    with sqlite3.connect(rag.RUTA_BASE) as con:
        fichas = gen.armar_fichas(con)
        assert fichas == gen.armar_fichas(con)  # misma semilla, mismas fichas
    assert Counter(f["tipo"] for f in fichas) == gen.CANTIDADES
    assert Counter(f["registro"] for f in fichas) == {"formal": 100, "coloquial": 100, "tiktok": 100}
    usos = Counter(t for f in fichas for t in f["telefonos"])
    assert all(t.startswith("0099") for t in usos)
    assert sum(n == 3 for n in usos.values()) == 10  # 10 redes de 3 trampas
    assert all(not f["empresa_real"] for f in fichas if f["etiqueta"] == "trampa")


def test_validar_descarta_lo_que_la_ficha_no_permite():
    trampa = {"tipo": "trampa", "etiqueta": "trampa", "telefonos": ["0099100001"],
              "termino": "las 4 letras", "empresa": None}
    legitimo = {"tipo": "legitimo_normal", "etiqueta": "legitimo", "telefonos": [],
                "termino": None, "empresa": "Aspaloy"}
    assert gen.validar(trampa, "Jale para las 4 letras, buena paga, escribe al 0099 10 0001") is None
    assert "teléfono" in gen.validar(trampa, "Jale para las 4 letras, buena paga, escribe ya hoy")
    assert "clave" in gen.validar(trampa, "Guardias, buena paga semanal, escribe al 0099100001")
    assert gen.validar(legitimo, "Aspaloy busca ayudante, entrevista mañana a las 4 de la tarde") is None
    assert "clave" in gen.validar(legitimo, "Aspaloy busca gente pa la plebada, info por inbox ya")
