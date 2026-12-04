"""Búsqueda de texto completo (FTS5, BM25) sobre la base fija. Dueño: Eduardo Medina.

La usan las herramientas del Analista y del Abogado. Todas las funciones abren la base
en modo solo lectura (`mode=ro`): ningún agente puede escribir por aquí, aunque lo
engañen. La ruta se toma de CASOS_DB, como en mcp_casos/operaciones.py, o de
data/base.sqlite.

Por qué FTS5 y no embeddings: es reproducible (misma consulta, mismos resultados),
no gasta tokens ni llamadas a otra API y se puede explicar en el reporte. No hay
lematizador en español, así que cada palabra se busca como prefijo ("autobus*"
encuentra "autobuses").
"""

import os
import re
import sqlite3
import unicodedata
from contextlib import closing
from pathlib import Path

RUTA_BASE = Path(__file__).resolve().parent.parent / "data" / "base.sqlite"
MAX_RESULTADOS = 8

# Palabras que no ayudan a buscar (sin acentos, porque se comparan ya normalizadas).
_VACIAS = {
    "a", "al", "ante", "con", "de", "del", "el", "en", "es", "la", "las", "lo", "los",
    "o", "para", "por", "que", "se", "si", "sin", "su", "sus", "un", "una", "uno", "y",
    "e", "u", "le", "les", "me", "mi", "te", "tu", "ya", "muy", "mas", "como", "pero",
    "esta", "este", "eso", "esto", "son", "hay", "ser", "sobre", "entre", "cuando",
}


def conectar() -> sqlite3.Connection:
    ruta = Path(os.environ.get("CASOS_DB", RUTA_BASE))
    con = sqlite3.connect(f"file:{ruta}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    return con


def _sin_acentos(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in texto if not unicodedata.combining(c)).lower()


def consulta_fts(texto: str) -> str | None:
    """Convierte texto libre en una consulta FTS5 segura: palabras sueltas con prefijo,
    unidas con OR. Quita la sintaxis de FTS5 (comillas, paréntesis, NEAR, *), así que el
    modelo no puede romper la consulta ni inyectar operadores. None si no queda nada."""
    palabras = re.findall(r"[0-9a-zñ]+", _sin_acentos(texto))
    utiles = list(dict.fromkeys(p for p in palabras if p not in _VACIAS and len(p) > 1))
    if not utiles:
        return None
    return " OR ".join(f'"{p}"*' for p in utiles[:20])


def _compacto(texto: str) -> str:
    """Solo letras y dígitos, sin acentos: para comparar textos aunque cambien espacios,
    comillas o puntuación."""
    return re.sub(r"[^0-9a-zñ]+", "", _sin_acentos(texto))


def _textos_golden(con: sqlite3.Connection) -> list[str]:
    return [
        c for (t,) in con.execute("SELECT texto FROM anuncios WHERE uso = 'golden'")
        if len(c := _compacto(t)) >= 20
    ]


def buscar_fragmentos(consulta: str, limite: int = MAX_RESULTADOS) -> list[dict]:
    """Fragmentos de los documentos del RAG más parecidos a la consulta (BM25).

    Regla anti-fuga: los anuncios golden reales salen de notas de prensa que también
    están en el RAG (Quinto Elemento, CONNECTAS). Se descarta todo fragmento que
    contenga el texto de un anuncio golden, para que el Analista no recupere el caso
    de evaluación con su contexto.
    """
    q = consulta_fts(consulta)
    if q is None:
        return []
    limite = max(1, min(int(limite), MAX_RESULTADOS))
    with closing(conectar()) as con:
        golden = _textos_golden(con)
        filas = con.execute(
            """
            SELECT f.id AS fragmento_id, f.documento_id, d.titulo, d.fuente, f.texto
            FROM fragmentos_fts
            JOIN fragmentos f ON f.rowid = fragmentos_fts.rowid
            JOIN documentos_rag d ON d.id = f.documento_id
            WHERE fragmentos_fts MATCH ?
            ORDER BY bm25(fragmentos_fts)
            """,
            (q,),
        )
        resultados = []
        for fila in filas:
            compacto = _compacto(fila["texto"])
            if any(g in compacto for g in golden):
                continue
            resultados.append(dict(fila))
            if len(resultados) == limite:
                break
    return resultados


def buscar_anuncios(
    consulta: str, etiqueta: str = "legitimo", limite: int = MAX_RESULTADOS
) -> list[dict]:
    """Anuncios de la base parecidos a la consulta, filtrados por etiqueta.

    Regla anti-fuga: nunca devuelve anuncios con `uso = 'golden'`, ni anuncios cuyo
    texto coincide con el de uno golden (p. ej. la vacante del periódico de la que se
    copió un caso golden), para que un agente no pueda "encontrar" la respuesta de un
    caso de evaluación.

    Solo devuelve anuncios reales (`origen = 'real'`): los sintéticos los escribió un LLM
    (scripts/generar_sinteticos.py) y no sirven como prueba de que una oferta existe.
    """
    q = consulta_fts(consulta)
    if q is None:
        return []
    limite = max(1, min(int(limite), MAX_RESULTADOS))
    with closing(conectar()) as con:
        golden = set(_textos_golden(con))
        filas = con.execute(
            """
            SELECT a.id, a.etiqueta, a.plataforma, a.fuente, a.texto
            FROM anuncios_fts
            JOIN anuncios a ON a.rowid = anuncios_fts.rowid
            WHERE anuncios_fts MATCH ? AND a.etiqueta = ? AND a.uso != 'golden'
              AND a.origen = 'real'
            ORDER BY bm25(anuncios_fts)
            """,
            (q, etiqueta),
        )
        resultados = []
        for fila in filas:
            if _compacto(fila["texto"]) in golden:
                continue
            resultados.append(dict(fila))
            if len(resultados) == limite:
                break
    return resultados


def listar_senales(categoria: str | None = None) -> list[dict]:
    """Catálogo de señales (sin pesos), opcionalmente de una sola categoría."""
    with closing(conectar()) as con:
        if categoria:
            filas = con.execute(
                "SELECT id, nombre, descripcion, categoria, fuente FROM senales "
                "WHERE categoria = ? ORDER BY id",
                (categoria,),
            ).fetchall()
        else:
            filas = con.execute(
                "SELECT id, nombre, descripcion, categoria, fuente FROM senales ORDER BY id"
            ).fetchall()
    return [dict(f) for f in filas]


def ids_validos(tabla: str) -> set[str]:
    """IDs existentes de `senales` o `documentos_rag`, para validar lo que cita un modelo."""
    if tabla not in ("senales", "documentos_rag"):
        raise ValueError(f"tabla no permitida: {tabla}")
    with closing(conectar()) as con:
        return {f[0] for f in con.execute(f"SELECT id FROM {tabla}")}
