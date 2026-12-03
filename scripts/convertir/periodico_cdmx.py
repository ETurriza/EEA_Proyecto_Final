"""Periódico de Ofertas de Empleo CDMX (PDF) → data/raw/anuncios/legitimos_poe_cdmx.jsonl

Fuente: https://trabajo.cdmx.gob.mx/servicios/servicio/ofertas-de-empleo-cdmx
PDFs en data/raw/anuncios/fuente/cdmx/ con su nombre original (POE_2A_NOVIEMBRE_2026.pdf).
Licencia de Gobierno Abierto CDMX.

Cada fila de tabla (ID, puesto, empresa, salario mensual, experiencia, horario) se
convierte en un anuncio de texto. Ojo: es una ficha corta en registro formal, no un
post de redes; el generador sintético debe reescribir legítimos en tono coloquial.
"""

import re

import pymupdf

from . import RAW, escribir_jsonl, limpio

FUENTE = RAW / "anuncios" / "fuente" / "cdmx"
DESTINO = RAW / "anuncios" / "legitimos_poe_cdmx.jsonl"
URL_BASE = "https://trabajo.cdmx.gob.mx/storage/app/media/"
ENCABEZADO = ["ID", "Puesto", "Empresa", "Salario", "Experiencia", "Horario"]
ESCOLARIDADES = (
    "Sin escolaridad", "Primaria", "Secundaria", "Bachillerato", "Carrera técnica",
    "Carrera Técnica", "Técnico", "Licenciatura", "Posgrado", "Maestría",
)
MESES = {
    "ENERO": 1, "FEBRERO": 2, "MARZO": 3, "ABRIL": 4, "MAYO": 5, "JUNIO": 6, "JULIO": 7,
    "AGOSTO": 8, "SEPTIEMBRE": 9, "OCTUBRE": 10, "NOVIEMBRE": 11, "DICIEMBRE": 12,
}
# Errores de ligaduras del PDF ("defni e" = "define").
CORRECCIONES = {"defni e": "define", "ofci ina": "oficina", "fni anz": "finanz"}


def _texto_celda(valor: str | None) -> str:
    texto = limpio((valor or "").replace("\n", " "))
    for malo, bueno in CORRECCIONES.items():
        texto = texto.replace(malo, bueno)
    return texto


def _edicion(nombre_pdf: str) -> tuple[str, str]:
    """POE_2A_NOVIEMBRE_2026.pdf → ('2026-11-16', '2026-11b')."""
    m = re.match(r"POE_(\d)A_([A-Z]+)_(\d{4})", nombre_pdf.upper())
    if not m:
        raise ValueError(f"Nombre de PDF inesperado: {nombre_pdf}")
    quincena, mes, anio = int(m[1]), MESES[m[2]], m[3]
    return f"{anio}-{mes:02d}-{1 if quincena == 1 else 16:02d}", f"{anio}-{mes:02d}{'a' if quincena == 1 else 'b'}"


def _escolaridad(pagina: pymupdf.Page, tabla_y0: float) -> str | None:
    """El nivel de escolaridad está en un bloque de texto justo arriba de cada tabla."""
    candidatos = [
        (tabla_y0 - b[1], " ".join(b[4].split()))
        for b in pagina.get_text("blocks")
        if 0 < tabla_y0 - b[1] < 90 and " ".join(b[4].split()) in ESCOLARIDADES
    ]
    return min(candidatos)[1] if candidatos else None


def _anuncio(fila: dict, escolaridad: str | None) -> str:
    lineas = [
        f"Vacante: {fila['Puesto']}",
        f"Empresa: {fila['Empresa']}",
        f"Sueldo: ${fila['Salario']} mensuales" if fila["Salario"] else None,
        f"Experiencia: {fila['Experiencia']}" if fila["Experiencia"] else None,
        f"Horario: {fila['Horario']}" if fila["Horario"] else None,
        f"Escolaridad: {escolaridad}" if escolaridad else None,
        f"Postulación: Servicio Nacional de Empleo CDMX, vacante ID {fila['ID']} (trabajo.cdmx.gob.mx)",
    ]
    return "\n".join(l for l in lineas if l)


def convertir_pdf(ruta) -> list[dict]:
    fecha, edicion = _edicion(ruta.name)
    registros, vistos = [], set()
    doc = pymupdf.open(ruta)
    for pagina in doc:
        for tabla in pagina.find_tables().tables:
            filas = tabla.extract()
            if not filas or [_texto_celda(c) for c in filas[0]] != ENCABEZADO:
                continue
            escolaridad = _escolaridad(pagina, tabla.bbox[1])
            for celdas in filas[1:]:
                fila = dict(zip(ENCABEZADO, (_texto_celda(c) for c in celdas)))
                if not re.fullmatch(r"\d{8}", fila["ID"]) or not fila["Puesto"] or fila["ID"] in vistos:
                    continue
                vistos.add(fila["ID"])
                registros.append({
                    "id": f"poe-cdmx-{edicion}-{fila['ID']}",
                    "texto": _anuncio(fila, escolaridad),
                    "etiqueta": "legitimo",
                    "origen": "real",
                    "uso": "escala",
                    "fuente": f"Periódico de Ofertas de Empleo CDMX ({ruta.stem})",
                    "url_fuente": URL_BASE + ruta.name,
                    "plataforma": "boletin",
                    "fecha": fecha,
                    "notas": f"id_sne={fila['ID']}; empresa={fila['Empresa']}; escolaridad={escolaridad or ''}",
                })
    return registros


def convertir() -> list[dict]:
    registros = []
    for ruta in sorted(FUENTE.glob("POE_*.pdf")):
        registros += convertir_pdf(ruta)
    escribir_jsonl(DESTINO, registros)
    return registros


if __name__ == "__main__":
    convertir()
