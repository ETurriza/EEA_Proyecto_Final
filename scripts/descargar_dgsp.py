"""Descarga el padrón federal de empresas de seguridad privada autorizadas (DGSP, SSPC).

    uv run python -m scripts.descargar_dgsp

No hay archivo descargable: es una tabla web paginada (~30 páginas de 50 empresas).
Se guardan las páginas tal cual en data/raw/empresas/fuente/dgsp/ y después
scripts/convertir/dgsp.py las transforma. Una petición cada 2 segundos.
"""

import http.cookiejar
import re
import time
import urllib.parse
import urllib.request

from scripts.convertir import RAW

URL = "https://dgsp.sspc.gob.mx/Regulacion_De_Empresas/Empresas_Autorizadas"
DESTINO = RAW / "empresas" / "fuente" / "dgsp"
PAUSA_S = 2
AGENTE = "Mozilla/5.0 (proyecto academico ITAM; descarga unica del padron publico)"


def descargar() -> int:
    DESTINO.mkdir(parents=True, exist_ok=True)
    opener = urllib.request.build_opener(
        urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
    )
    opener.addheaders = [("User-Agent", AGENTE)]

    primera = opener.open(URL, timeout=60).read()
    (DESTINO / "pagina_01.html").write_bytes(primera)
    ultima = max(int(n) for n in re.findall(rb"change\((\d+)\)", primera))
    print(f"página 1 de {ultima}")

    for hoja in range(2, ultima + 1):
        time.sleep(PAUSA_S)
        datos = urllib.parse.urlencode({
            "Hoja": hoja, "Expediente": "", "Nombre_empresa": "", "Id_estado_matriz": 0,
        }).encode()
        (DESTINO / f"pagina_{hoja:02d}.html").write_bytes(opener.open(URL, datos, timeout=60).read())
        print(f"página {hoja} de {ultima}")
    return ultima


if __name__ == "__main__":
    descargar()
