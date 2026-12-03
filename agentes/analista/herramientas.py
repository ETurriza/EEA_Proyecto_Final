"""Herramientas del Analista de riesgo sobre el RAG y el catálogo de señales.

Dueño: Eduardo Medina

Son funciones normales: ADK las convierte en herramientas y sus docstrings son lo
que ve el modelo. Son envoltorios finos sobre comun.rag, que abre la base en modo
solo lectura (`mode=ro`): el Analista no puede escribir nada, aunque lo engañen.
"""

from comun import rag

# Recorte de cada fragmento: suficiente para citar una o dos oraciones sin llenar el
# contexto del modelo con 8 fragmentos completos (~1,000 caracteres cada uno).
MAX_CARACTERES = 600
MAX_FRAGMENTOS = 5

CATEGORIAS = ("contacto", "empresa", "oferta", "lugar", "lenguaje")


def _recortar(texto: str, limite: int = MAX_CARACTERES) -> str:
    texto = " ".join((texto or "").split())
    if len(texto) <= limite:
        return texto
    corte = texto.rfind(" ", 0, limite)
    return texto[: corte if corte > 0 else limite] + " […]"


def buscar_patrones(consulta: str) -> dict:
    """Busca en los documentos de referencia (estudios del Colmex, REDIM, UNODC, alertas
    de policías cibernéticas y notas de prensa) fragmentos que describan patrones de
    reclutamiento o de fraude laboral parecidos a lo que dice el anuncio.

    Escribe la consulta con palabras concretas del anuncio o del patrón que quieres
    comprobar, p. ej. "central de autobuses boleto pagado", "las 4 letras empresa",
    "jornaleros agrícolas hospedaje transporte", "cobro por adelantado trabajo remoto".
    Se busca por palabras (no por significado); varias búsquedas cortas funcionan mejor
    que una larga.

    Args:
        consulta: Palabras a buscar.

    Returns:
        "fragmentos": lista de fragmentos, del más al menos parecido. Cada uno trae
        documento_id (el que debes poner en una cita), titulo, fuente y texto (recortado).
        Lista vacía si nada coincide.
    """
    fragmentos = rag.buscar_fragmentos(consulta or "", limite=MAX_FRAGMENTOS)
    return {
        "consulta": consulta,
        "fragmentos": [
            {
                "documento_id": f["documento_id"],
                "titulo": f["titulo"],
                "fuente": f["fuente"],
                "texto": _recortar(f["texto"]),
            }
            for f in fragmentos
        ],
    }


def listar_senales(categoria: str | None = None) -> dict:
    """Devuelve el catálogo de señales de riesgo que puedes reportar. Cada senal_id que
    pongas en tu evaluación tiene que ser un id de este catálogo.

    Las señales cuya descripción dice "AMBIGUA" también aparecen en empleos legítimos:
    solo cuentan junto con otras señales.

    Args:
        categoria: Opcional. Una de "contacto", "empresa", "oferta", "lugar" o
            "lenguaje". Sin categoría, devuelve el catálogo completo.

    Returns:
        "senales": lista con id, nombre, descripcion, categoria y fuente de cada señal.
    """
    if categoria and categoria not in CATEGORIAS:
        return {
            "senales": [],
            "error": f"Categoría desconocida: {categoria}. Usa una de {', '.join(CATEGORIAS)}.",
        }
    return {"senales": rag.listar_senales(categoria or None)}
