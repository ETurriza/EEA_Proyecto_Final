"""Normalización de nombres de empresas para buscarlas en `empresas` y `alertas_sat`.

Se usa al cargar la base (columna `nombre_norm`) y la reutiliza el Verificador, para
que "Grupo IPS, S.A. de C.V." y "GRUPO IPS SA DE CV" se encuentren igual.
"""

import re
import unicodedata

# Sufijos societarios que no distinguen a una empresa de otra.
_SUFIJOS = re.compile(
    r"\b("
    r"S\s*A\s*P\s*I(\s*DE\s*C\s*V)?|S\s*A\s*B(\s*DE\s*C\s*V)?|S\s*A(\s*DE\s*C\s*V)?|"
    r"S\s*DE\s*R\s*L(\s*DE\s*C\s*V)?|S\s*C(\s*DE\s*R\s*L)?|S\s*C\s*P|A\s*C|S\s*A\s*S|"
    r"DE\s*C\s*V|SOCIEDAD\s+ANONIMA(\s+DE\s+CAPITAL\s+VARIABLE)?|SOCIEDAD\s+CIVIL|"
    r"SOCIEDAD\s+DE\s+RESPONSABILIDAD\s+LIMITADA(\s+DE\s+CAPITAL\s+VARIABLE)?|"
    r"ASOCIACION\s+CIVIL"
    r")\s*$"
)


def normalizar_nombre(nombre: str) -> str:
    """Mayúsculas, sin acentos ni puntuación, sin sufijo societario, espacios simples."""
    texto = unicodedata.normalize("NFKD", nombre)
    texto = "".join(c for c in texto if not unicodedata.combining(c)).upper()
    texto = re.sub(r"[^A-Z0-9Ñ&]+", " ", texto).strip()
    anterior = None
    while anterior != texto:  # puede haber más de un sufijo ("S.C. DE R.L. DE C.V.")
        anterior = texto
        texto = _SUFIJOS.sub("", texto).strip()
    return texto
