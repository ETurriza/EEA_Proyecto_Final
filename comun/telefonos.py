"""Extracción y normalización de teléfonos mexicanos.

Se usa en la carga de la base (tabla `telefonos`) y la reutiliza el Verificador
para buscar el mismo número en otros anuncios o casos.

Los reclutadores escriben los números de formas que evaden los filtros de las
plataformas (red teaming de Turriza, RL08): con palabras ("cero cero, tres tres…") o en
pares ("33 12 34 56 78"). `extraer` cubre las dos.
"""

import re
import unicodedata

# 10 dígitos con separadores opcionales, con prefijo +52 / 52 / 1 opcional.
# Cubre: 33 1234 5678, (55) 1234-5678, 656.123.4567, +52 1 33 1234 5678, wa.me/523312345678
_PATRON = re.compile(
    r"(?<!\d)(?:\+?52[\s.-]?)?(?:1[\s.-]?)?\(?\d{2,3}\)?[\s.-]?\d{3,4}[\s.-]?\d{4}(?!\d)"
)
# 10 dígitos en cinco pares: 33 12 34 56 78, 33-12-34-56-78, 33.12.34.56.78
_PATRON_PARES = re.compile(r"(?<!\d)\d{2}(?:[\s.-]\d{2}){4}(?!\d)")

_DIGITOS = {
    "cero": "0", "uno": "1", "un": "1", "dos": "2", "tres": "3", "cuatro": "4",
    "cinco": "5", "seis": "6", "siete": "7", "ocho": "8", "nueve": "9",
}
_PALABRA = r"(?:cero|uno|un|dos|tres|cuatro|cinco|seis|siete|ocho|nueve)"
# Una corrida de 7 o más dígitos escritos con palabras, separados por espacios, comas,
# guiones, puntos o "y". Con 7 o más no se confunde con "dos o tres días".
_CORRIDA_PALABRAS = re.compile(rf"\b{_PALABRA}(?:[\s,.\-]+(?:y\s+)?{_PALABRA}\b){{6,}}")


def _sin_acentos(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in texto if not unicodedata.combining(c))


def palabras_a_digitos(texto: str) -> str:
    """Cambia cada número escrito con palabras ("cero cero, tres tres, uno cero…") por sus
    dígitos juntos ("0033 10…"). El resto del texto queda igual, salvo los acentos."""
    def a_digitos(m: re.Match) -> str:
        return "".join(_DIGITOS[p] for p in re.findall(_PALABRA, m.group()))

    return _CORRIDA_PALABRAS.sub(a_digitos, _sin_acentos(texto).lower())


def normalizar(telefono: str) -> str | None:
    """Devuelve los últimos 10 dígitos, o None si no hay suficientes."""
    digitos = re.sub(r"\D", "", telefono)
    return digitos[-10:] if len(digitos) >= 10 else None


def digitos_del_texto(texto: str) -> str:
    """Todos los dígitos del texto, contando los escritos con palabras. Sirve para comprobar
    que un teléfono que dio un modelo de verdad está en el anuncio."""
    return re.sub(r"\D", "", palabras_a_digitos(texto))


def extraer(texto: str) -> list[str]:
    """Teléfonos normalizados que aparecen en el texto, sin repetir y en orden.
    Incluye los escritos con palabras y los escritos en pares."""
    convertido = palabras_a_digitos(texto)
    encontrados = sorted(
        [*_PATRON.finditer(convertido), *_PATRON_PARES.finditer(convertido)],
        key=lambda m: m.start(),
    )
    vistos: dict[str, None] = {}
    for coincidencia in encontrados:
        numero = normalizar(coincidencia.group())
        if numero:
            vistos.setdefault(numero)
    return list(vistos)
