"""Documentos para RAG. Dueño: Eduardo Medina.

Archivos:
    data/raw/rag/documentos.csv   columnas: id, titulo, fuente, url_fuente, fecha, archivo
    data/raw/rag/textos/<archivo> texto plano (.txt o .md) de cada documento

Cada documento se parte en fragmentos por párrafos de hasta ~TAM_FRAGMENTO caracteres.
La búsqueda usa el índice FTS5 `fragmentos_fts` (BM25), que construir_base reconstruye al final.
"""

import sqlite3
from pathlib import Path

from . import ErrorDatos, exigir, leer_csv

TAM_FRAGMENTO = 1200


def fragmentar(texto: str, tam: int = TAM_FRAGMENTO) -> list[str]:
    fragmentos: list[str] = []
    actual = ""
    for parrafo in (p.strip() for p in texto.split("\n\n")):
        if not parrafo:
            continue
        if actual and len(actual) + len(parrafo) + 2 > tam:
            fragmentos.append(actual)
            actual = parrafo
        else:
            actual = f"{actual}\n\n{parrafo}" if actual else parrafo
    if actual:
        fragmentos.append(actual)
    return fragmentos


def cargar(con: sqlite3.Connection, raw: Path) -> int:
    ruta = raw / "rag" / "documentos.csv"
    if not ruta.exists():
        return 0
    total = 0
    for n, fila in leer_csv(ruta):
        donde = f"{ruta}:{n}"
        exigir(fila, ["id", "titulo", "fuente", "archivo"], donde)
        archivo = raw / "rag" / "textos" / fila["archivo"]
        if not archivo.exists():
            raise ErrorDatos(f"{donde}: no existe {archivo}")
        con.execute(
            "INSERT INTO documentos_rag (id, titulo, fuente, url_fuente, fecha, ruta_archivo) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (fila["id"], fila["titulo"], fila["fuente"], fila["url_fuente"], fila["fecha"],
             str(archivo.relative_to(raw))),
        )
        for i, texto in enumerate(fragmentar(archivo.read_text(encoding="utf-8"))):
            con.execute(
                "INSERT INTO fragmentos (id, documento_id, orden, texto) VALUES (?, ?, ?, ?)",
                (f"{fila['id']}#{i}", fila["id"], i, texto),
            )
        total += 1
    return total
