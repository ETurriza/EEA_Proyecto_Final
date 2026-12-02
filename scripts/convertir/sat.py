"""Listas públicas del SAT → data/raw/alertas_sat.csv

Fuentes (en data/raw/empresas/fuente/sat/):
    Listado_Completo_69-B.csv  http://omawww.sat.gob.mx/cifras_sat/Documents/Listado_Completo_69-B.csv
    No localizados.csv         http://omawww.sat.gob.mx/cifras_sat/Documents/No%20localizados.csv

Del 69-B solo se quedan las situaciones vigentes ("Presunto" y "Definitivo").
"Desvirtuado" y "Sentencia favorable" son contribuyentes que demostraron que sus
operaciones eran reales: incluirlos generaría falsos positivos.
"""

import csv
import io

from . import RAW, escribir_csv, limpio

FUENTE = RAW / "empresas" / "fuente" / "sat"
DESTINO = RAW / "alertas_sat.csv"
COLUMNAS = ["rfc", "nombre", "lista", "situacion", "entidad", "fecha"]
SITUACIONES_69B = {"Presunto", "Definitivo"}


def _lista_69b() -> list[dict]:
    lineas = (FUENTE / "Listado_Completo_69-B.csv").read_text(encoding="cp1252").splitlines()
    inicio = next(i for i, linea in enumerate(lineas) if linea.startswith("No,RFC,"))
    filas = []
    for r in csv.DictReader(io.StringIO("\n".join(lineas[inicio:]))):
        situacion = limpio(r["Situación del contribuyente"])
        if situacion not in SITUACIONES_69B:
            continue
        fecha = r["Publicación página SAT definitivos"] if situacion == "Definitivo" else r["Publicación página SAT presuntos"]
        filas.append({
            "rfc": limpio(r["RFC"]).upper(),
            "nombre": limpio(r["Nombre del Contribuyente"]),
            "lista": "69b",
            "situacion": situacion,
            "entidad": None,
            "fecha": limpio(fecha) or None,
        })
    return filas


def _no_localizados() -> list[dict]:
    with (FUENTE / "No localizados.csv").open(encoding="cp1252", newline="") as f:
        return [
            {
                "rfc": limpio(r["RFC"]).upper(),
                "nombre": limpio(r["RAZON SOCIAL"]),
                "lista": "no_localizados",
                "situacion": limpio(r["SUPUESTO"]) or None,
                "entidad": limpio(r["ENTIDAD FEDERATIVA"]) or None,
                "fecha": limpio(r["FECHA DE PRIMERA PUBLICACION"]) or None,
            }
            for r in csv.DictReader(f)
            if r.get("RFC")
        ]


def convertir() -> list[dict]:
    filas = _lista_69b() + _no_localizados()
    escribir_csv(DESTINO, COLUMNAS, filas)
    return filas


if __name__ == "__main__":
    convertir()
