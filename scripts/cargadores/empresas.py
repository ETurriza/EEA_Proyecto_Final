"""Registro de empresas para el Verificador. Dueño: Adolfo Yunes.

Archivos: data/raw/empresas/*.csv, ya normalizados a estas columnas:
    id, nombre, rfc, domicilio, municipio, estado, actividad, telefono, fuente, clave_fuente
`fuente` ∈ {denue, seguridad_privada, repse}.

Las descargas originales (pesadas) van en data/raw/empresas/fuente/ y no se versionan;
un script aparte las filtra y normaliza a estos CSV.
"""

import sqlite3
from pathlib import Path

from comun import telefonos

from . import ErrorDatos, exigir, leer_csv

COLUMNAS = [
    "id", "nombre", "rfc", "domicilio", "municipio", "estado",
    "actividad", "telefono", "fuente", "clave_fuente",
]


def cargar(con: sqlite3.Connection, raw: Path) -> int:
    total = 0
    for ruta in sorted((raw / "empresas").glob("*.csv")):
        for n, fila in leer_csv(ruta):
            donde = f"{ruta}:{n}"
            exigir(fila, ["id", "nombre", "fuente"], donde)
            fila = {c: fila.get(c) for c in COLUMNAS}
            if fila["telefono"]:
                fila["telefono"] = telefonos.normalizar(fila["telefono"])
            try:
                con.execute(
                    f"INSERT INTO empresas ({', '.join(COLUMNAS)}) "
                    f"VALUES ({', '.join(':' + c for c in COLUMNAS)})",
                    fila,
                )
            except sqlite3.IntegrityError as e:
                raise ErrorDatos(f"{donde} (id={fila['id']}): {e}") from e
            total += 1
    return total
