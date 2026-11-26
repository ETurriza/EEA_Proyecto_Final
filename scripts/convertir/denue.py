"""DENUE (INEGI), sector 56 → data/raw/empresas/denue.csv

Fuente: https://www.inegi.org.mx/contenidos/masiva/denue/denue_00_56_csv.zip
Descomprimido en data/raw/empresas/fuente/denue/denue_00_56_csv/.
Licencia: términos de libre uso de INEGI ("Fuente: INEGI, DENUE").

Se quedan solo las actividades relevantes para el Verificador:
    5613xx  agencias de colocación, empleo temporal, suministro de personal
    5616xx  servicios de protección y custodia (seguridad privada)
"""

import csv

from . import RAW, escribir_csv, limpio

ORIGEN = RAW / "empresas" / "fuente" / "denue" / "denue_00_56_csv" / "conjunto_de_datos" / "denue_inegi_56_.csv"
DESTINO = RAW / "empresas" / "denue.csv"
PREFIJOS_SCIAN = ("5613", "5616")
COLUMNAS = [
    "id", "nombre", "razon_social", "rfc", "domicilio", "municipio", "estado", "actividad",
    "telefono", "correo", "sitio_web", "fuente", "clave_fuente",
]


def _domicilio(r: dict) -> str:
    calle = limpio(f"{r['TIPO_VIAL']} {r['NOM_VIAL']} {r['NUMERO_EXT']}{r['LETRA_EXT'] or ''}")
    if r["NUMERO_INT"] and r["NUMERO_INT"] != "0":
        calle += f" int. {limpio(r['NUMERO_INT'])}"
    partes = [calle, limpio(f"{r['TIPO_ASENT']} {r['NOMB_ASENT']}")]
    if r["COD_POSTAL"]:
        partes.append(f"C.P. {r['COD_POSTAL']}")
    return ", ".join(p for p in partes if p)


def convertir() -> list[dict]:
    filas = []
    with ORIGEN.open(encoding="latin-1", newline="") as f:
        for r in csv.DictReader(f):
            if not r["CODIGO_ACT"].startswith(PREFIJOS_SCIAN):
                continue
            filas.append({
                "id": f"denue-{r['ID']}",
                "nombre": limpio(r["NOM_ESTAB"]),
                "razon_social": limpio(r["RAZ_SOCIAL"]) or None,
                "rfc": None,  # el DENUE no publica RFC
                "domicilio": _domicilio(r),
                "municipio": limpio(r["MUNICIPIO"]),
                "estado": limpio(r["ENTIDAD"]),
                "actividad": f"{r['CODIGO_ACT']} {limpio(r['NOMBRE_ACT'])}",
                "telefono": limpio(r["TELEFONO"]) or None,
                "correo": limpio(r["CORREOELEC"]).lower() or None,
                "sitio_web": limpio(r["WWW"]).lower() or None,
                "fuente": "denue",
                "clave_fuente": r["CLEE"],
            })
    escribir_csv(DESTINO, COLUMNAS, filas)
    return filas


if __name__ == "__main__":
    convertir()
