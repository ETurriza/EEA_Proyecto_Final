"""Validaciones de la base después de cargarla.

Errores (detienen la construcción):
    - Fuga referencia → golden: el mismo texto (normalizado) aparece con uso
      'referencia' y con uso 'golden'.
Avisos (se reportan, no detienen):
    - Una misma url_fuente tiene anuncios en 'referencia' y en 'golden'
      (p. ej. variantes de un mismo anuncio real): revisar a mano.
    - Señales del catálogo que ningún anuncio usa.
"""

import re
import sqlite3


def _normalizar(texto: str) -> str:
    return re.sub(r"\W+", " ", texto.lower()).strip()


def validar(con: sqlite3.Connection) -> tuple[list[str], list[str]]:
    errores: list[str] = []
    avisos: list[str] = []

    por_texto: dict[str, dict[str, list[str]]] = {}
    for id_, texto, uso in con.execute("SELECT id, texto, uso FROM anuncios"):
        por_texto.setdefault(_normalizar(texto), {}).setdefault(uso, []).append(id_)
    for usos in por_texto.values():
        if "referencia" in usos and "golden" in usos:
            errores.append(
                f"Fuga: mismo texto en referencia {usos['referencia']} y golden {usos['golden']}"
            )

    for url, refs, golds in con.execute(
        """
        SELECT url_fuente,
               group_concat(CASE WHEN uso = 'referencia' THEN id END),
               group_concat(CASE WHEN uso = 'golden' THEN id END)
        FROM anuncios
        WHERE url_fuente IS NOT NULL
        GROUP BY url_fuente
        HAVING sum(uso = 'referencia') > 0 AND sum(uso = 'golden') > 0
        """
    ):
        avisos.append(f"Misma fuente {url} en referencia [{refs}] y golden [{golds}]")

    sin_uso = [
        fila[0]
        for fila in con.execute(
            "SELECT id FROM senales WHERE id NOT IN (SELECT senal_id FROM anuncio_senales)"
        )
    ]
    if sin_uso:
        avisos.append(f"Señales sin ningún anuncio que las tenga: {', '.join(sin_uso)}")

    return errores, avisos


def resumen(con: sqlite3.Connection) -> str:
    lineas = []
    for tabla in ["senales", "anuncios", "empresas", "alertas_sat", "documentos_rag", "fragmentos", "casos", "telefonos"]:
        (n,) = con.execute(f"SELECT count(*) FROM {tabla}").fetchone()
        lineas.append(f"  {tabla:<15}{n:>6}")
    filas = con.execute(
        "SELECT uso, etiqueta, origen, count(*) FROM anuncios GROUP BY 1, 2, 3 ORDER BY 1, 2, 3"
    ).fetchall()
    if filas:
        lineas.append("  anuncios por uso / etiqueta / origen:")
        lineas += [f"    {u:<11}{e:<10}{o:<10}{n:>5}" for u, e, o, n in filas]
    return "\n".join(lineas)
