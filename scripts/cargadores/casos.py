"""Semilla de la tabla `casos`. Dueño: Eduardo Turriza.

Archivo: data/raw/casos_semilla.jsonl. Un caso por línea:
    {"id": "...", "anuncio_id": "...", "creado_en": "AAAA-MM-DDTHH:MM:SS",
     "etiqueta": "...", "accion": "...", "estado": "...", "justificacion": "...",
     "solicitud": "...", "aprobado_por": "...", "decidido_en": "...",
     "telefonos": ["...", ...]}

Son casos "históricos" que ya existían antes de que corra el sistema; permiten
probar, por ejemplo, que el Verificador encuentre el mismo teléfono en un caso previo.
"""

import sqlite3
from pathlib import Path

from comun import telefonos

from . import ErrorDatos, exigir, leer_jsonl

COLUMNAS = [
    "id", "anuncio_id", "creado_en", "etiqueta", "accion", "justificacion",
    "solicitud", "estado", "aprobado_por", "decidido_en",
]


def cargar(con: sqlite3.Connection, raw: Path) -> int:
    ruta = raw / "casos_semilla.jsonl"
    if not ruta.exists():
        return 0
    total = 0
    for n, reg in leer_jsonl(ruta):
        donde = f"{ruta}:{n}"
        exigir(reg, ["id", "creado_en", "etiqueta", "accion", "estado"], donde)
        fila = {c: reg.get(c) for c in COLUMNAS}
        try:
            con.execute(
                f"INSERT INTO casos ({', '.join(COLUMNAS)}, es_semilla) "
                f"VALUES ({', '.join(':' + c for c in COLUMNAS)}, 1)",
                fila,
            )
        except sqlite3.IntegrityError as e:
            raise ErrorDatos(f"{donde} (id={reg['id']}): {e}") from e
        numeros = {telefonos.normalizar(t) for t in reg.get("telefonos", [])} - {None}
        con.executemany(
            "INSERT INTO telefonos (telefono, caso_id) VALUES (?, ?)",
            [(t, reg["id"]) for t in sorted(numeros)],
        )
        total += 1
    return total
