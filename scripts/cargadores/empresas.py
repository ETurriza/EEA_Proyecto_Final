"""Registro de empresas para el Verificador. Dueño: Adolfo Yunes.

Archivos: data/raw/empresas/*.csv, ya normalizados a estas columnas:
    id, nombre, razon_social, rfc, domicilio, municipio, estado, actividad,
    telefono, correo, sitio_web, fuente, clave_fuente
`fuente` ∈ {denue, seguridad_privada, repse}. `nombre_norm` se calcula al cargar.

Las descargas originales van en data/raw/empresas/fuente/ (no se versionan) y los
scripts de scripts/convertir/ las transforman en estos CSV.
"""

import sqlite3
from pathlib import Path

from comun import telefonos
from comun.empresas import normalizar_nombre

from . import ErrorDatos, exigir, leer_csv

COLUMNAS = [
    "id", "nombre", "razon_social", "nombre_norm", "rfc", "domicilio", "municipio",
    "estado", "actividad", "telefono", "correo", "sitio_web", "fuente", "clave_fuente",
]


def cargar(con: sqlite3.Connection, raw: Path) -> int:
    total = 0
    for ruta in sorted((raw / "empresas").glob("*.csv")):
        for n, fila in leer_csv(ruta):
            donde = f"{ruta}:{n}"
            exigir(fila, ["id", "nombre", "fuente"], donde)
            fila = {c: fila.get(c) for c in COLUMNAS}
            fila["nombre_norm"] = normalizar_nombre(fila["nombre"])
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
