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


# ---------------------------------------------------------------- v2: sin atajos
import json  # noqa: E402

from scripts import auditar_sinteticos as auditoria  # noqa: E402


def test_auditoria_encuentra_una_palabra_que_delata_la_etiqueta():
    """Como la v1: todas las trampas decían "semanales" y ningún otro anuncio lo decía."""
    registros = ([{"etiqueta": "trampa", "texto": f"guardia {i} pago semanales"} for i in range(20)]
                 + [{"etiqueta": "legitimo", "texto": f"guardia {i} pago mensuales"} for i in range(20)])
    palabras = {h["palabra"] for h in auditoria.atajos(registros)}
    assert {"semanales", "mensuales"} <= palabras
    assert "guardia" not in palabras and "pago" not in palabras  # salen en las dos etiquetas


@pytest.mark.skipif(not gen.SALIDA.exists(), reason="requiere sinteticos.jsonl")
def test_los_sinteticos_no_tienen_una_palabra_que_delate_la_etiqueta():
    registros = [json.loads(l) for l in gen.SALIDA.read_text(encoding="utf-8").splitlines() if l]
    assert auditoria.atajos(registros) == []


def test_el_periodo_del_sueldo_depende_del_sector_no_de_la_etiqueta():
    rnd = gen.random.Random(1)
    assert gen.sector_de("Cortador de limón") == "campo_obra"
    assert gen.sector_de("Guardia de seguridad") == "seguridad_transporte"
    assert gen.sector_de("Auxiliar administrativo") == "otros"
    periodos = {gen.periodo_de("Guardia de seguridad", rnd) for _ in range(200)}
    assert periodos == {"diario", "semanal", "quincenal", "mensual"}
    assert gen.semanal_de("$10,170 mensuales") == pytest.approx(10_170 / 4.33)
    assert gen.escribir_sueldo(2_000, "mensual") == "$8,700 mensuales"
    assert gen.escribir_sueldo(6_000, "diario") == "$1,000 diarios"
