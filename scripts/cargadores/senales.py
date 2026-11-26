"""Catálogo de señales. Dueño: Eduardo Medina.

Archivo: data/raw/senales.csv
Columnas: id, nombre, descripcion, categoria, fuente, url_fuente
"""

import sqlite3
from pathlib import Path

from . import ErrorDatos, exigir, leer_csv

CATEGORIAS = {"contacto", "empresa", "oferta", "lugar", "lenguaje"}


def cargar(con: sqlite3.Connection, raw: Path) -> int:
    ruta = raw / "senales.csv"
    if not ruta.exists():
        return 0
    total = 0
    for n, fila in leer_csv(ruta):
        donde = f"{ruta}:{n}"
        exigir(fila, ["id", "nombre", "descripcion", "categoria", "fuente"], donde)
        if fila["categoria"] not in CATEGORIAS:
            raise ErrorDatos(f"{donde}: categoria '{fila['categoria']}' no está en {sorted(CATEGORIAS)}")
        try:
            con.execute(
                "INSERT INTO senales (id, nombre, descripcion, categoria, fuente, url_fuente) "
                "VALUES (:id, :nombre, :descripcion, :categoria, :fuente, :url_fuente)",
                fila,
            )
        except sqlite3.IntegrityError as e:
            raise ErrorDatos(f"{donde} (id={fila['id']}): {e}") from e
        total += 1
    return total
