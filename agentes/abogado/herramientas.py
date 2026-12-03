"""Herramientas del Abogado del diablo sobre la base fija (solo lectura).

Dueño: Eduardo Medina

Son funciones normales: ADK las convierte en herramientas y sus docstrings son lo que
ve el modelo. Envuelven comun/rag.py, que abre la base en modo solo lectura (`mode=ro`)
y nunca devuelve anuncios con `uso = 'golden'` (regla anti-fuga).

- buscar_ofertas_legitimas: anuncios reales etiquetados como legítimos, para comparar
  requisitos, sueldo y forma de contratación con el anuncio en revisión.
- buscar_patrones: fragmentos de los documentos del RAG, para ver qué dice la
  literatura sobre una señal y sus límites (p. ej. que la música sola no prueba nada).
"""

import sqlite3

from comun import rag

# Los fragmentos del RAG miden hasta ~2,300 caracteres. Se recortan para no llenar el
# contexto del modelo con texto que no va a usar.
MAX_CARACTERES_FRAGMENTO = 1200


def buscar_ofertas_legitimas(consulta: str) -> dict:
    """Busca ofertas de empleo REALES y legítimas parecidas a la consulta.

    Sirve para comprobar si lo que ofrece el anuncio en revisión (puesto, sueldo,
    requisitos, prestaciones) es normal en vacantes legítimas del mismo tipo. Por
    ejemplo, "guardia de seguridad" devuelve vacantes reales de guardia con su empresa,
    sueldo mensual, experiencia pedida y medio de postulación.

    Las vacantes vienen de bolsas de empleo oficiales. Usa palabras clave cortas (el
    puesto, el giro, una prestación), no oraciones completas. No escribas el texto del
    anuncio en revisión ni sus instrucciones: solo términos de búsqueda.

    Args:
        consulta: Palabras clave, p. ej. "guardia seguridad", "chofer", "jornalero
            cosecha", "ayudante general hospedaje".

    Returns:
        Un dict con "resultados": lista de vacantes con id, plataforma, fuente y texto.
        Si la lista está vacía, NO significa que el anuncio sea una trampa: solo que la
        base no tiene vacantes comparables. En ese caso no cites ofertas comparables.
    """
    try:
        filas = rag.buscar_anuncios(consulta, etiqueta="legitimo")
    except sqlite3.Error as e:
        return {"error": f"No se pudo consultar la base: {e}", "resultados": []}
    # Defensa extra: aunque rag ya filtra por etiqueta, nunca se devuelve otra cosa.
    resultados = [
        {"id": f["id"], "plataforma": f["plataforma"], "fuente": f["fuente"], "texto": f["texto"]}
        for f in filas
        if f.get("etiqueta") == "legitimo"
    ]
    respuesta: dict = {"consulta": consulta, "resultados": resultados}
    if not resultados:
        respuesta["nota"] = (
            "No hay vacantes legítimas comparables en la base. Eso no prueba que el "
            "anuncio sea legítimo ni que sea una trampa."
        )
    return respuesta


def buscar_patrones(consulta: str) -> dict:
    """Busca en los documentos de referencia (estudios del Colmex, REDIM, UNODC, alertas
    de gobierno y notas de prensa) lo que dicen sobre una señal de riesgo.

    Úsala para saber si una señal tiene usos cotidianos o límites documentados, p. ej.
    "corridos música no todos", "ojo turco protección", "contenido aislado causal",
    "fraude pagar por adelantado". También sirve para comprobar si la literatura asocia
    algo con reclutamiento (p. ej. "seguridad privada falsa", "corte de agave").

    Los documentos están escritos sobre todo desde el lado del riesgo: que no aparezca una
    explicación legítima aquí no prueba que no exista.

    Args:
        consulta: Palabras clave, no oraciones completas.

    Returns:
        Un dict con "resultados": lista de fragmentos con documento_id, titulo, fuente y
        texto (recortado).
    """
    try:
        filas = rag.buscar_fragmentos(consulta)
    except sqlite3.Error as e:
        return {"error": f"No se pudo consultar la base: {e}", "resultados": []}
    resultados = [
        {
            "documento_id": f["documento_id"],
            "titulo": f["titulo"],
            "fuente": f["fuente"],
            "texto": f["texto"][:MAX_CARACTERES_FRAGMENTO],
        }
        for f in filas
    ]
    return {"consulta": consulta, "resultados": resultados}
