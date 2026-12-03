"""Construye data/base.sqlite desde cero: esquema + datos de data/raw/ + validaciones.

Uso (desde la raíz del repo):
    python -m scripts.construir_base

Es determinista: con los mismos archivos en data/raw/ produce la misma base.
Si una validación falla, borra la base a medias y termina con error.
"""

import sqlite3
import sys
from pathlib import Path

from scripts.cargadores import alertas_sat, anuncios, casos, empresas, rag, senales
from scripts.validar import resumen, validar

RAIZ = Path(__file__).resolve().parent.parent
ESQUEMA = RAIZ / "data" / "esquema.sql"
RAW = RAIZ / "data" / "raw"
BASE = RAIZ / "data" / "base.sqlite"

# El orden importa: anuncios referencia a senales; casos y telefonos a anuncios.
CARGADORES = [
    ("senales", senales.cargar),
    ("anuncios", anuncios.cargar),
    ("empresas", empresas.cargar),
    ("alertas_sat", alertas_sat.cargar),
    ("rag", rag.cargar),
    ("casos", casos.cargar),
]


# Índices FTS5 de contenido externo (ver data/esquema.sql).
INDICES_FTS = ["fragmentos_fts", "anuncios_fts"]


def reconstruir_indices(con: sqlite3.Connection) -> None:
    """Llena los índices de texto completo con lo que ya se cargó."""
    for indice in INDICES_FTS:
        con.execute(f"INSERT INTO {indice}({indice}) VALUES ('rebuild')")


def construir(ruta: Path = BASE, raw: Path = RAW) -> list[str]:
    """Crea la base y devuelve los avisos. Lanza ValueError si hay errores."""
    ruta.unlink(missing_ok=True)
    con = sqlite3.connect(ruta)
    try:
        con.executescript(ESQUEMA.read_text(encoding="utf-8"))
        con.execute("PRAGMA foreign_keys = ON")
        with con:
            for _, cargar in CARGADORES:
                cargar(con, raw)
            reconstruir_indices(con)
        errores, avisos = validar(con)
        if errores:
            raise ValueError("Validación fallida:\n  " + "\n  ".join(errores))
        return avisos
    except Exception:
        con.close()
        ruta.unlink(missing_ok=True)
        raise
    finally:
        con.close()


def main() -> int:
    try:
        avisos = construir()
    except ValueError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1
    with sqlite3.connect(BASE) as con:
        print(f"Base creada en {BASE.relative_to(RAIZ)}\n{resumen(con)}")
    for aviso in avisos:
        print(f"AVISO: {aviso}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
