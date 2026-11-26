"""Anuncios. Cada archivo .jsonl de data/raw/anuncios/ tiene su dueño:

    legitimos.jsonl       Adolfo Yunes   (boletines estatales de empleo)
    trampas_reales.jsonl  Eduardo Medina (prensa y alertas de fiscalías)
    sinteticos.jsonl      Eduardo Turriza (generador documentado)

Un anuncio por línea:
    {"id": "...", "texto": "...", "etiqueta": "trampa|legitimo|dudoso",
     "origen": "real|sintetico", "uso": "referencia|golden|escala", "fuente": "...",
     "url_fuente": "...", "plataforma": "...", "fecha": "AAAA-MM-DD",
     "formato": "texto|imagen", "ruta_imagen": "...", "notas": "...",
     "senales": ["id_senal", ...], "telefonos": ["...", ...]}

`senales` y `telefonos` son opcionales. Los teléfonos que aparecen en el texto se
extraen solos; `telefonos` sirve para los que solo están en la imagen.
"""

import sqlite3
from pathlib import Path

from comun import telefonos

from . import ErrorDatos, exigir, leer_jsonl

OBLIGATORIOS = ["id", "texto", "etiqueta", "origen", "uso", "fuente"]
COLUMNAS = [
    "id", "texto", "formato", "ruta_imagen", "plataforma", "fecha",
    "etiqueta", "origen", "uso", "fuente", "url_fuente", "notas",
]


def cargar(con: sqlite3.Connection, raw: Path) -> int:
    total = 0
    for ruta in sorted((raw / "anuncios").glob("*.jsonl")):
        for n, reg in leer_jsonl(ruta):
            donde = f"{ruta}:{n}"
            exigir(reg, OBLIGATORIOS, donde)
            fila = {c: reg.get(c) for c in COLUMNAS}
            fila["formato"] = fila["formato"] or "texto"
            try:
                con.execute(
                    f"INSERT INTO anuncios ({', '.join(COLUMNAS)}) "
                    f"VALUES ({', '.join(':' + c for c in COLUMNAS)})",
                    fila,
                )
                for senal in reg.get("senales", []):
                    con.execute(
                        "INSERT INTO anuncio_senales (anuncio_id, senal_id) VALUES (?, ?)",
                        (reg["id"], senal),
                    )
            except sqlite3.IntegrityError as e:
                raise ErrorDatos(f"{donde} (id={reg['id']}): {e}") from e

            numeros = dict.fromkeys(telefonos.extraer(reg["texto"]))
            for t in reg.get("telefonos", []):
                if (normal := telefonos.normalizar(t)):
                    numeros.setdefault(normal)
            con.executemany(
                "INSERT INTO telefonos (telefono, anuncio_id) VALUES (?, ?)",
                [(t, reg["id"]) for t in numeros],
            )
            total += 1
    return total
