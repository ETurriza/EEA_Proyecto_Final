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


# ---------------------------------------------------------------- v2: metadatos del patrullaje
from datetime import date  # noqa: E402

from comun.contratos import MetadatosAnuncio  # noqa: E402


def _dias(m: dict) -> int:
    return (date.fromisoformat(m["fecha_publicacion"]) - date.fromisoformat(m["cuenta_creada"])).days


def test_metadatos_reproducibles_y_por_ficha():
    ficha = {"id": "sint-007", "etiqueta": "trampa", "registro": "tiktok", "empresa": None}
    m = gen.armar_metadatos(ficha)
    assert m == gen.armar_metadatos(dict(ficha))  # misma semilla e id, mismos metadatos
    assert m != gen.armar_metadatos(ficha, semilla=1)
    assert "2026-11-01" <= m["fecha_publicacion"] <= "2026-11-30"
    assert _dias(m) >= 1
    assert m["cuenta_publicante"].startswith("@")  # en TikTok, un usuario


@pytest.mark.skipif(not rag.RUTA_BASE.exists(), reason="requiere data/base.sqlite")
def test_metadatos_no_cambian_los_demas_campos_y_se_traslapan():
    with sqlite3.connect(rag.RUTA_BASE) as con:
        fichas = gen.armar_fichas(con)
    # Los metadatos usan su propio Random: quitar una ficha no cambia los de las demás.
    assert all(f["metadatos"] == gen.armar_metadatos(f) for f in fichas)
    sin = [{k: v for k, v in f.items() if k != "metadatos"} for f in fichas]
    # Campos ajenos a los metadatos: los de la v2 (sint-001 es una trampa de escolta).
    assert sin[0]["id"] == "sint-001" and sin[0]["puesto"] == "escolta"
    assert sin[0]["sueldo"] == "$31,500 quincenales"
    dias = {e: [_dias(f["metadatos"]) for f in fichas if f["etiqueta"] == e]
            for e in ("trampa", "legitimo", "dudoso")}
    nuevas = {e: sum(d <= 30 for d in ds) / len(ds) for e, ds in dias.items()}
    # Señal real: las trampas tienden a venir de cuentas nuevas y los legítimos de viejas...
    assert nuevas["trampa"] > 0.5 > nuevas["legitimo"]
    # ...pero no un atajo: hay trampas desde cuentas viejas y legítimos desde cuentas nuevas.
    assert sum(d > 365 for d in dias["trampa"]) >= 10
    assert sum(d <= 30 for d in dias["legitimo"]) >= 10
    # El nombre de la cuenta tampoco delata la etiqueta.
    nombres = [{"etiqueta": f["etiqueta"], "texto": f["metadatos"]["cuenta_publicante"]}
               for f in fichas]
    assert auditoria.atajos(nombres) == []


@pytest.mark.skipif(not gen.SALIDA.exists(), reason="requiere sinteticos.jsonl")
def test_cada_sintetico_trae_metadatos_validos():
    for linea in gen.SALIDA.read_text(encoding="utf-8").splitlines():
        r = json.loads(linea)
        assert "anuncio_id" not in r["metadatos"]
        m = MetadatosAnuncio(anuncio_id=r["id"], **r["metadatos"])
        assert m.canal == "patrullaje" and m.plataforma == r["plataforma"]
        assert m.fecha_publicacion and m.cuenta_publicante and m.cuenta_creada
        assert m.cuenta_creada < m.fecha_publicacion


def test_agregar_metadatos_no_toca_texto_ni_etiqueta(tmp_path):
    ficha = {"id": "sint-001", "tipo": "trampa", "etiqueta": "trampa", "registro": "formal",
             "plataforma": "facebook", "senales": ["x"], "empresa": None}
    ficha["metadatos"] = gen.armar_metadatos(ficha)
    original = {"id": "sint-001", "texto": "Se busca escolta", "etiqueta": "trampa",
                "plataforma": "facebook", "senales": ["x"]}
    ruta = tmp_path / "s.jsonl"
    ruta.write_text(json.dumps(original, ensure_ascii=False) + "\n", encoding="utf-8")
    assert gen.agregar_metadatos([ficha], ruta) == 1
    nuevo = json.loads(ruta.read_text(encoding="utf-8"))
    assert nuevo.pop("metadatos") == gen.metadatos_de(ficha)
    assert nuevo == original
    assert gen._registro(ficha, "Se busca escolta")["metadatos"] == gen.metadatos_de(ficha)


def test_escala_manda_los_metadatos_con_el_anuncio_id():
    from evals.escala.correr import metadatos

    con = {"id": "sint-001", "plataforma": "tiktok",
           "metadatos": {"canal": "patrullaje", "plataforma": "tiktok",
                         "fecha_publicacion": "2026-11-20", "cuenta_creada": "2026-11-10",
                         "cuenta_publicante": "@empleos.gdl"}}
    m = MetadatosAnuncio(**metadatos(con))
    assert m.anuncio_id == "sint-001" and m.cuenta_creada == "2026-11-10"
    assert metadatos({"id": "x", "plataforma": "facebook"}) == {
        "canal": "patrullaje", "plataforma": "facebook", "anuncio_id": "x"}
