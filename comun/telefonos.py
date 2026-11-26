"""Extracción y normalización de teléfonos mexicanos.

Se usa en la carga de la base (tabla `telefonos`) y la reutiliza el Verificador
para buscar el mismo número en otros anuncios o casos.
"""

import re

# 10 dígitos con separadores opcionales, con prefijo +52 / 52 / 1 opcional.
# Cubre: 33 1234 5678, (55) 1234-5678, 656.123.4567, +52 1 33 1234 5678, wa.me/523312345678
_PATRON = re.compile(
    r"(?<!\d)(?:\+?52[\s.-]?)?(?:1[\s.-]?)?\(?\d{2,3}\)?[\s.-]?\d{3,4}[\s.-]?\d{4}(?!\d)"
)


def normalizar(telefono: str) -> str | None:
    """Devuelve los últimos 10 dígitos, o None si no hay suficientes."""
    digitos = re.sub(r"\D", "", telefono)
    return digitos[-10:] if len(digitos) >= 10 else None


def extraer(texto: str) -> list[str]:
    """Teléfonos normalizados que aparecen en el texto, sin repetir y en orden."""
    vistos: dict[str, None] = {}
    for coincidencia in _PATRON.finditer(texto):
        numero = normalizar(coincidencia.group())
        if numero:
            vistos.setdefault(numero)
    return list(vistos)
