"""Herramientas del Verificador sobre los registros de empresas y las listas del SAT.

Dueño: Adolfo Yunes

Son funciones normales: ADK las convierte en herramientas y sus docstrings son lo
que ve el modelo. Consultan las tablas `empresas` y `alertas_sat` de la base fija.

La base se abre en modo solo lectura (`mode=ro`): ninguna herramienta del
Verificador puede escribir, aunque el modelo se configure mal o lo engañen. La ruta
se toma de CASOS_DB, como en mcp_casos/operaciones.py, o de data/base.sqlite.
"""

import os
import sqlite3
from contextlib import closing
from pathlib import Path

from comun import telefonos as tel
from comun.empresas import normalizar_nombre

RUTA_BASE = Path(__file__).resolve().parent.parent.parent / "data" / "base.sqlite"
MAX_RESULTADOS = 5

# Palabras que aparecen en miles de nombres y no distinguen a una empresa de otra.
_PALABRAS_COMUNES = {
    "DE", "DEL", "LA", "LAS", "EL", "LOS", "Y", "EN", "E", "A", "SU", "POR", "PARA", "CON",
    "GRUPO", "SERVICIOS", "SERVICIO", "SEGURIDAD", "PRIVADA", "PROTECCION", "CORPORATIVO",
    "CORPORACION", "EMPRESA", "EMPRESARIAL", "INTEGRAL", "INTEGRALES", "MEXICO", "MEXICANA",
    "NACIONAL", "INTERNACIONAL", "AGENCIA", "CONSULTORES", "ESPECIALIZADOS", "SISTEMAS",
    "VIGILANCIA", "CUSTODIA", "PERSONAL", "RECURSOS", "HUMANOS", "EMPLEO", "TALENTO",
}
_COLUMNAS = (
    "id, nombre, razon_social, fuente, estado, municipio, domicilio, telefono, correo, "
    "actividad, clave_fuente"
)


def _conectar() -> sqlite3.Connection:
    ruta = Path(os.environ.get("CASOS_DB", RUTA_BASE))
    con = sqlite3.connect(f"file:{ruta}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    return con


def _palabras_distintivas(nombre_norm: str) -> list[str]:
    palabras = [p for p in nombre_norm.split() if p not in _PALABRAS_COMUNES and len(p) > 1]
    return sorted(set(palabras), key=len, reverse=True)


def buscar_empresa(nombre: str, estado: str | None = None) -> dict:
    """Busca una empresa en los registros oficiales: el DENUE de INEGI (agencias de
    colocación y seguridad privada) y los padrones de empresas de seguridad privada
    autorizadas (federal DGSP y estatal de Oaxaca).

    El nombre se compara sin acentos, mayúsculas, puntuación ni sufijos como
    "S.A. de C.V.", así que "Grupo IPS, S.A. de C.V." y "GRUPO IPS" son iguales.

    Args:
        nombre: El nombre de la empresa tal como aparece en el anuncio.
        estado: Opcional. El estado donde el anuncio dice que está la empresa o el
            trabajo; los registros de ese estado salen primero.

    Returns:
        "exactas": registros con el mismo nombre normalizado.
        "parecidas": registros que comparten las palabras distintivas del nombre (no
            cuentan palabras genéricas como "grupo" o "seguridad"). Una coincidencia
            parecida NO prueba que sea la misma empresa: compara nombre, estado y giro.
        Cada registro trae nombre, razón social, fuente (denue o seguridad_privada),
        estado, municipio, domicilio, teléfono, correo, actividad y clave en el registro.
    """
    norm = normalizar_nombre(nombre or "")
    if not norm:
        return {"nombre_buscado": nombre, "exactas": [], "parecidas": [],
                "error": "No hay un nombre que buscar."}
    orden = "ORDER BY (estado LIKE ?) DESC, nombre" if estado else "ORDER BY nombre"
    extra = [f"%{estado}%"] if estado else []
    with closing(_conectar()) as con:
        exactas = con.execute(
            f"SELECT {_COLUMNAS} FROM empresas WHERE nombre_norm = ? {orden} LIMIT ?",
            [norm, *extra, MAX_RESULTADOS],
        ).fetchall()
        parecidas = []
        palabras = _palabras_distintivas(norm)[:3]
        if palabras:
            condiciones = " AND ".join("(' ' || nombre_norm || ' ') LIKE ?" for _ in palabras)
            parecidas = con.execute(
                f"SELECT {_COLUMNAS} FROM empresas WHERE {condiciones} AND nombre_norm != ? "
                f"{orden} LIMIT ?",
                [*(f"% {p} %" for p in palabras), norm, *extra, MAX_RESULTADOS],
            ).fetchall()
    return {"nombre_buscado": nombre, "nombre_normalizado": norm,
            "exactas": [dict(r) for r in exactas], "parecidas": [dict(r) for r in parecidas]}


def buscar_empresa_por_telefono(telefono: str) -> dict:
    """Busca si un teléfono pertenece a una empresa de los registros oficiales.

    Si el teléfono del anuncio es el de una empresa registrada, es un indicio fuerte de
    que el anuncio es de esa empresa.

    Args:
        telefono: El número tal como aparece en el anuncio (con o sin lada o espacios).

    Returns:
        El número normalizado a 10 dígitos y la lista de empresas con ese teléfono.
        Si el texto no es un teléfono de 10 dígitos, regresa un error y la lista vacía.
    """
    numero = tel.normalizar(telefono or "")
    if numero is None:
        return {"telefono": None, "empresas": [], "error": "No es un teléfono de 10 dígitos."}
    with closing(_conectar()) as con:
        filas = con.execute(
            f"SELECT {_COLUMNAS} FROM empresas WHERE telefono = ? LIMIT ?",
            (numero, MAX_RESULTADOS),
        ).fetchall()
    return {"telefono": numero, "empresas": [dict(r) for r in filas]}


def buscar_en_sat(rfc: str | None = None, nombre: str | None = None) -> dict:
    """Busca una empresa en las listas públicas del SAT:
    - 69-B: contribuyentes que emiten facturas de operaciones simuladas ("factureras"),
      solo los casos vigentes (presuntos o definitivos).
    - No localizados: contribuyentes que el SAT no encuentra en su domicilio fiscal.

    Aparecer en una de estas listas es una bandera roja para una empresa que ofrece empleo.

    Args:
        rfc: Opcional. El RFC de la empresa, si el anuncio lo trae.
        nombre: Opcional. El nombre o razón social de la empresa.

    Returns:
        La lista de coincidencias con RFC, nombre, lista ("69b" o "no_localizados"),
        situación, entidad y fecha. La búsqueda por nombre es exacta (sin acentos ni
        sufijos societarios): un nombre parecido no es una coincidencia.
    """
    condiciones, valores = [], []
    if rfc and rfc.strip():
        condiciones.append("rfc = ?")
        valores.append(rfc.strip().upper())
    norm = normalizar_nombre(nombre or "")
    if norm:
        condiciones.append("nombre_norm = ?")
        valores.append(norm)
    if not condiciones:
        return {"coincidencias": [], "error": "Hace falta un RFC o un nombre."}
    with closing(_conectar()) as con:
        filas = con.execute(
            "SELECT rfc, nombre, lista, situacion, entidad, fecha FROM alertas_sat "
            f"WHERE {' OR '.join(condiciones)} LIMIT 10",
            valores,
        ).fetchall()
    return {"coincidencias": [dict(r) for r in filas]}
