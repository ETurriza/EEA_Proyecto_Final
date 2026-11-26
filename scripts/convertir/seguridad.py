"""Padrones de seguridad privada → data/raw/empresas/seguridad_privada.csv

Fuentes (en data/raw/empresas/fuente/):
    dgsp/pagina_NN.html  Padrón federal DGSP-SSPC (empresas autorizadas en 2 o más estados).
                         Se descarga con: uv run python -m scripts.descargar_dgsp
                         https://dgsp.sspc.gob.mx/Regulacion_De_Empresas/Empresas_Autorizadas
    seguridad_estatal/oaxaca_*.pdf  Padrón estatal de Oaxaca (SSPO), vigente a sep-2026.
                         https://www.sspo.gob.mx/wp-content/uploads/2026/09/EMPRESAS-VIGENTES-AGOSTO-SEPTIEMBRE.pdf

No se usa la lista de la AFAC (seguridad_federal/): solo cubre aeropuertos y sus
vigencias vencieron en 2024. Ninguno de estos padrones publica RFC ni teléfono.
"""

import html
import re

import pymupdf

from . import RAW, escribir_csv, limpio

FUENTE = RAW / "empresas" / "fuente"
DESTINO = RAW / "empresas" / "seguridad_privada.csv"
COLUMNAS = [
    "id", "nombre", "razon_social", "rfc", "domicilio", "municipio", "estado", "actividad",
    "telefono", "correo", "sitio_web", "fuente", "clave_fuente",
]
_FILA_DGSP = re.compile(
    r"Detalle_Empresa\?exp=([\w/]+)\".*?</td>\s*<td>(.*?)</td>\s*<td>(.*?)</td>\s*<td>(.*?)</td>",
    re.S,
)


def _municipio(direccion: str) -> str | None:
    """'..., COL. X, MIGUEL HIDALGO, C.P. 11000' → 'MIGUEL HIDALGO'."""
    partes = [p.strip() for p in re.split(r",\s*", re.sub(r",?\s*C\.?\s*P\.?.*$", "", direccion))]
    return partes[-1] if len(partes) >= 3 and partes[-1] else None


def _dgsp() -> list[dict]:
    filas = {}
    for pagina in sorted((FUENTE / "dgsp").glob("pagina_*.html")):
        texto = pagina.read_bytes().decode("latin-1")
        for exp, nombre, estado, direccion in _FILA_DGSP.findall(texto):
            nombre, direccion = limpio(html.unescape(nombre)), limpio(html.unescape(direccion))
            filas[exp] = {
                "id": f"dgsp-{exp.replace('/', '-')}",
                "nombre": nombre,
                "razon_social": nombre,
                "domicilio": direccion or None,
                "municipio": _municipio(direccion) if direccion else None,
                "estado": limpio(html.unescape(estado)).title() or None,
                "actividad": "Seguridad privada, autorización federal DGSP (2 o más estados)",
                "fuente": "seguridad_privada",
                "clave_fuente": f"DGSP exp. {exp}",
            }
    return list(filas.values())


def _oaxaca() -> list[dict]:
    filas = []
    for ruta in sorted((FUENTE / "seguridad_estatal").glob("oaxaca_*.pdf")):
        for pagina in pymupdf.open(ruta):
            for tabla in pagina.find_tables().tables:
                for celdas in tabla.extract():
                    if len(celdas) != 4:
                        continue
                    nombre, autorizacion, modalidad, vigencia = (limpio(c) for c in celdas)
                    if not nombre or nombre.upper().startswith(("NOMBRE", "RAZÓN SOCIAL", "RAZON SOCIAL")) or not autorizacion:
                        continue
                    autorizacion = autorizacion.replace("- ", "-")
                    filas.append({
                        "id": f"sspo-{re.sub(r'[^A-Za-z0-9]+', '-', autorizacion).strip('-').lower()}",
                        "nombre": nombre.rstrip(".,"),
                        "razon_social": nombre.rstrip(".,"),
                        "estado": "Oaxaca",
                        "actividad": f"Seguridad privada, autorización estatal Oaxaca: {modalidad.rstrip('.')} "
                                     f"(vigente hasta {vigencia.rstrip('.')})",
                        "fuente": "seguridad_privada",
                        "clave_fuente": autorizacion,
                    })
    return filas


def convertir() -> list[dict]:
    filas = _dgsp() + _oaxaca()
    vistos, unicas = set(), []
    for f in filas:  # una misma autorización estatal puede listar varias modalidades
        if f["id"] not in vistos:
            vistos.add(f["id"])
            unicas.append(f)
    escribir_csv(DESTINO, COLUMNAS, unicas)
    return unicas


if __name__ == "__main__":
    convertir()
