"""Operaciones sobre la tabla de casos. Dueño: Eduardo Turriza.

Son funciones normales: el servidor MCP (servidor.py) las importa y las registra
como herramientas sin reescribirlas. Sus docstrings son lo que ve el modelo, así
que están escritos para que los entienda cualquier cliente MCP, no solo nuestros
agentes.

Cada función abre y cierra su propia conexión a la base. La ruta se toma de la
variable de entorno CASOS_DB; si no existe, se usa data/base.sqlite (ruta
absoluta, porque adk web corre desde otra carpeta).
"""

import os
import sqlite3
import uuid
from contextlib import closing
from datetime import datetime
from pathlib import Path
from typing import Literal

from comun import telefonos as tel
from comun.contratos import Etiqueta

RUTA_BASE = Path(__file__).resolve().parent.parent / "data" / "base.sqlite"


def _conectar() -> sqlite3.Connection:
    con = sqlite3.connect(os.environ.get("CASOS_DB", RUTA_BASE))
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


def buscar_telefono(telefono: str) -> dict:
    """Busca un número de teléfono en los casos y anuncios que la unidad ya revisó.

    Sirve para saber si el mismo número apareció antes en otras ofertas de empleo,
    aunque las publicara otra cuenta. Acepta el número con o sin lada, espacios o
    guiones (p. ej. "33 1234 5678" o "+52 33 1234 5678").

    Args:
        telefono: El número tal como aparece en el anuncio.

    Returns:
        El número normalizado a 10 dígitos, la lista de casos donde aparece (id,
        acción, estado y fecha) y la lista de IDs de anuncios donde aparece. Si el
        texto no es un teléfono de 10 dígitos, regresa un error y listas vacías.
    """
    numero = tel.normalizar(telefono)
    if numero is None:
        return {"telefono": None, "casos": [], "anuncios": [],
                "error": "No es un teléfono de 10 dígitos."}
    with closing(_conectar()) as con:
        casos = con.execute(
            """SELECT DISTINCT c.id, c.accion, c.estado, c.creado_en
               FROM telefonos t JOIN casos c ON c.id = t.caso_id
               WHERE t.telefono = ? ORDER BY c.creado_en""",
            (numero,),
        ).fetchall()
        anuncios = con.execute(
            """SELECT DISTINCT anuncio_id FROM telefonos
               WHERE telefono = ? AND anuncio_id IS NOT NULL ORDER BY anuncio_id""",
            (numero,),
        ).fetchall()
    return {"telefono": numero, "casos": [dict(c) for c in casos],
            "anuncios": [a["anuncio_id"] for a in anuncios]}


def buscar_caso(caso_id: str) -> dict:
    """Devuelve un caso completo: qué se decidió, por qué, el texto de la solicitud y sus teléfonos.

    Args:
        caso_id: El ID del caso, p. ej. "CS-001" o "C-3f9a1b2c".

    Returns:
        Los datos del caso, o un error si no existe.
    """
    with closing(_conectar()) as con:
        caso = con.execute("SELECT * FROM casos WHERE id = ?", (caso_id,)).fetchone()
        if caso is None:
            return {"error": f"No existe el caso {caso_id}."}
        numeros = con.execute(
            "SELECT telefono FROM telefonos WHERE caso_id = ? ORDER BY telefono", (caso_id,)
        ).fetchall()
    return {**dict(caso), "telefonos": [n["telefono"] for n in numeros]}


def registrar_caso(
    accion: Literal["baja", "alerta"],
    etiqueta: Etiqueta,
    justificacion: str,
    solicitud: str,
    telefonos: list[str] | None = None,
    anuncio_id: str | None = None,
) -> dict:
    """Registra un caso aprobado y guarda el texto de la solicitud que se envía a la plataforma.

    ESCRIBE en la base. Solo se ejecuta después de que un analista humano aprobó la
    acción. El envío a la plataforma es simulado: se guarda el texto de la solicitud.

    Args:
        accion: "baja" (pedir a la plataforma que quite el anuncio) o "alerta" (alerta
            preventiva). No se registra ninguna otra acción.
        etiqueta: "trampa", "legitimo" o "dudoso".
        justificacion: Por qué se tomó la decisión, con los hechos verificados.
        solicitud: El texto de la solicitud de baja o de la alerta.
        telefonos: Los teléfonos del anuncio, para detectarlos en anuncios futuros.
        anuncio_id: El ID del anuncio de origen. Si no existe en la base, el caso se
            registra sin él y la respuesta lo avisa.

    Returns:
        El ID del caso nuevo y su estado ("aprobado"), más un aviso si se ignoró el
        anuncio_id; o un error si la acción no es válida.
    """
    if accion not in ("baja", "alerta"):
        return {"error": f"Acción no permitida: {accion}. Solo se registran 'baja' o 'alerta'."}
    caso_id = f"C-{uuid.uuid4().hex[:8]}"
    ahora = datetime.now().isoformat(timespec="seconds")
    numeros = sorted({tel.normalizar(t) for t in (telefonos or [])} - {None})
    aviso = None
    with closing(_conectar()) as con, con:
        # El modelo puede mandar un anuncio_id que no existe (p. ej. el canal "patrullaje").
        # Eso no debe tumbar un registro que el analista ya aprobó (Clase 8: se controla en
        # código, no con la instrucción).
        if anuncio_id and con.execute(
            "SELECT 1 FROM anuncios WHERE id = ?", (anuncio_id,)
        ).fetchone() is None:
            aviso = f"anuncio_id {anuncio_id!r} no existe en la base; el caso se registró sin él."
            anuncio_id = None
        con.execute(
            """INSERT INTO casos (id, anuncio_id, creado_en, etiqueta, accion, justificacion,
                                  solicitud, estado, decidido_en)
               VALUES (?, ?, ?, ?, ?, ?, ?, 'aprobado', ?)""",
            (caso_id, anuncio_id, ahora, etiqueta, accion, justificacion, solicitud, ahora),
        )
        con.executemany(
            "INSERT INTO telefonos (telefono, caso_id) VALUES (?, ?)",
            [(n, caso_id) for n in numeros],
        )
    respuesta = {"caso_id": caso_id, "estado": "aprobado"}
    if aviso:
        respuesta["aviso"] = aviso
    return respuesta
