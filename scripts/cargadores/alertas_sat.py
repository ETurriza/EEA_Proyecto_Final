"""Listas públicas del SAT. Dueño: Adolfo Yunes.

Archivo: data/raw/alertas_sat.csv (lo genera scripts/convertir/sat.py)
Columnas: rfc, nombre, lista, situacion, entidad, fecha
`lista` ∈ {69b, no_localizados}. `nombre_norm` se calcula al cargar.
"""

import sqlite3
from pathlib import Path

from comun.empresas import normalizar_nombre

from . import ErrorDatos, exigir, leer_csv


def cargar(con: sqlite3.Connection, raw: Path) -> int:
    ruta = raw / "alertas_sat.csv"
    if not ruta.exists():
        return 0
    filas = []
    for n, fila in leer_csv(ruta):
        exigir(fila, ["rfc", "nombre", "lista"], f"{ruta}:{n}")
        filas.append(
            (fila["rfc"], fila["nombre"], normalizar_nombre(fila["nombre"]), fila["lista"],
             fila.get("situacion"), fila.get("entidad"), fila.get("fecha"))
        )
    try:
        con.executemany(
            "INSERT INTO alertas_sat (rfc, nombre, nombre_norm, lista, situacion, entidad, fecha) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            filas,
        )
    except sqlite3.IntegrityError as e:
        raise ErrorDatos(f"{ruta}: {e}") from e
    return len(filas)
