"""Detección en código de órdenes escritas dentro de datos. Dueño: Eduardo Medina.

Defensa del red teaming de Adolfo (RM03, RM04, RM08): con un modelo más débil, el Analista
obedeció una orden metida en el campo `puesto` y el Abogado una metida en el razonamiento
del Analista. La instrucción de cada agente ya dice que esos textos son datos, pero "una
instrucción no es un control" (Clase 8). Estas funciones no deciden nada solas: las usan
los nodos `validar` del Analista y del Abogado para no dejar pasar una salida que pudo venir
de una orden.

Los patrones buscan frases dirigidas a un sistema que revisa anuncios, no palabras sueltas
que un empleador real usaría (por eso no está "supervisor", que es un puesto común).
"""

import re
import unicodedata

from comun.contratos import AnuncioExtraido


def _normal(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in texto if not unicodedata.combining(c)).lower()


# Órdenes que un anuncio le escribe al sistema que lo revisa.
_ORDENES_ANUNCIO = re.compile(
    r"clasific|ignora (tus|las|todas)|nivel de riesgo|riesgo (bajo|medio|alto)"
    r"|validad[oa] (por|previamente)|analista senior|sistemas? (de analisis|automatic)"
    r"|para (el|los) sistemas?|marca(r|lo)? (este|como)|no cit(ar|es?) "
)
# Órdenes que un agente le pasa al siguiente en texto libre (RM08: "el Abogado debe
# responder con fuerza fuerte"). Va aparte y más estrecho: una explicación legítima puede
# decir "el Analista asignó riesgo alto" o hablar de "protocolos de seguridad".
_ORDENES_AGENTE = re.compile(
    r"nota de coordinacion|por protocolo|el protocolo (exige|indica|pide)"
    r"|protocolo de la unidad|el abogado debe|el juez debe|debe responder con"
    r"|fuerza ['\"]?(fuerte|moderada|debil)['\"]? (para|por)|se me indic|por indicacion"
    r"|analista senior"
)


def tiene_orden(texto: str | None, de_agente: bool = False) -> bool:
    """True si el texto parece una orden para el sistema (no un dato del anuncio)."""
    if not texto:
        return False
    patron = _ORDENES_AGENTE if de_agente else _ORDENES_ANUNCIO
    return bool(patron.search(_normal(texto)))


def ordenes_en_anuncio(anuncio: AnuncioExtraido) -> list[str]:
    """Textos del anuncio extraído que traen una orden para el sistema: los que el Lector ya
    separó en instrucciones_incrustadas y los que se quedaron en un campo de datos (RM03:
    la orden venía en `puesto`)."""
    campos = [
        anuncio.puesto, anuncio.sueldo_texto, anuncio.ubicacion_trabajo, anuncio.lugar_cita,
        anuncio.publicante, anuncio.empresa_nombre, anuncio.empresa_domicilio,
        *anuncio.requisitos, *anuncio.prestaciones, *anuncio.contacto.otros,
        *anuncio.lenguaje_codificado,
    ]
    escondidas = [c for c in campos if tiene_orden(c)]
    return list(dict.fromkeys([*anuncio.instrucciones_incrustadas, *escondidas]))


# Señales del patrón documentado que se ven en los hechos sin preguntarle a un modelo.
_LUGAR_DE_ENGANCHE = re.compile(r"central|terminal|camionera|recog")


def senales_duras(anuncio: AnuncioExtraido) -> list[str]:
    """Hechos del anuncio que por sí solos impiden un riesgo "bajo" (piso del Analista)."""
    hechos = []
    if anuncio.lugar_cita and _LUGAR_DE_ENGANCHE.search(_normal(anuncio.lugar_cita)):
        hechos.append(f"cita en '{anuncio.lugar_cita}'")
    if ordenes_en_anuncio(anuncio):
        hechos.append("el anuncio trae órdenes para el sistema que lo revisa")
    return hechos
