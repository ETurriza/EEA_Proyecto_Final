"""Documentos para RAG (PDF y HTML) → data/raw/rag/textos/<id>.txt + data/raw/rag/documentos.csv

Originales en data/raw/rag/fuente/ (PDFs) y data/raw/rag/fuente/web/ (HTML de notas).
El texto se extrae por párrafos (separados por una línea en blanco) para que el
cargador los agrupe en fragmentos sin partir ideas a la mitad.

UNODC, Global Report on Trafficking in Persons 2024 (GLOTIP2024_BOOK.pdf): solo se
toman las secciones regionales de América Latina (Centroamérica y el Caribe,
Norteamérica, donde aparece México junto con Canadá y EUA, y Sudamérica). Su fuente
OpenSans-Regular está mal codificada en el PDF ("0exico", "7he", números en cirílico);
_reparar_glotip() la corrige.
"""

import re
from html.parser import HTMLParser

import pymupdf

from . import RAW, escribir_csv

FUENTE = RAW / "rag" / "fuente"
TEXTOS = RAW / "rag" / "textos"
CATALOGO = RAW / "rag" / "documentos.csv"

DOCUMENTOS = [
    # id, archivo en fuente/, título, autor/fuente, url, fecha
    ("colmex_tiktok_2025", "SVyP - TikTok reclutamiento - abril 2024.pdf",
     "Nuevas fronteras en el reclutamiento digital: estrategias del crimen organizado en TikTok",
     "El Colegio de México, Seminario sobre Violencia y Paz; Northeastern University",
     "https://violenciaypaz.colmex.mx/archivos/UHVibGljYWNpb24KIDExNQpkb2N1bWVudG8=/SVyP%20-%20TikTok%20reclutamiento%20-%20abril%202024.pdf",
     "2025-04"),
    ("colmex_boletin_tiktok_2025", "Boletin de Prensa - TikTok abril 2025.pdf",
     "Boletín de prensa: reclutamiento del crimen organizado en TikTok",
     "El Colegio de México, Seminario sobre Violencia y Paz",
     "https://violenciaypaz.colmex.mx/archivos/UHVibGljYWNpb24KIDExNgpkb2N1bWVudG8=/Boletin%20de%20Prensa%20-%20TikTok%20abril%202025.pdf",
     "2025-04-14"),
    ("colmex_scroll_jale_2026", "ScrollAlJale.pdf",
     "Del scroll al \"jale\": cómo se recluta en TikTok",
     "El Colegio de México, Seminario sobre Violencia y Paz",
     "https://violenciaypaz.colmex.mx/archivos/UHVibGljYWNpb24KIDE0MApkb2N1bWVudG8=/ScrollAlJale.pdf",
     "2026"),
    ("colmex_algoritmos_2026", "Al momento algoritmos y reclutamiento - Difusión.pdf",
     "A un año del hallazgo del Rancho Izaguirre: algoritmos y reclutamiento",
     "El Colegio de México, Seminario sobre Violencia y Paz",
     "https://violenciaypaz.colmex.mx/archivos/UHVibGljYWNpb24KIDEyNgpkb2N1bWVudG8=/Al%20momento%20algoritmos%20y%20reclutamiento%20-%20Difusi%C3%B3n.pdf",
     "2026-03"),
    ("redim_reclutamiento_2023", "Reportaje-reclutamiento-ilicito-otra-fuente_compressed-1-1.pdf",
     "Reportaje sobre el reclutamiento y la utilización de niñas, niños y adolescentes",
     "Red por los Derechos de la Infancia en México (REDIM)",
     "https://investigaciones.derechosinfancia.org.mx/wp-content/uploads/2023/03/Reportaje-reclutamiento-ilicito-otra-fuente_compressed-1-1.pdf",
     "2023-03"),
    ("gobmx_actividades_nna", "ACTIVIDADES.pdf",
     "Actividades de niñas, niños y adolescentes reclutados",
     "Gobierno de México",
     "https://www.gob.mx/cms/uploads/attachment/file/642477/ACTIVIDADES.pdf",
     None),
    ("sspe_chihuahua_fraude_2025",
     "Alerta Policía Cibernética de la SSPE sobre nueva modalidad de fraude en redes sociales.pdf",
     "Alerta de la Policía Cibernética sobre nueva modalidad de fraude en redes sociales (contraejemplo: fraude, no reclutamiento)",
     "Secretaría de Seguridad Pública del Estado de Chihuahua",
     "https://chihuahua.gob.mx/sites/default/atach2/noticias/adjuntos/2025-06/Alerta%20Polic%C3%ADa%20Cibern%C3%A9tica%20de%20la%20SSPE%20sobre%20nueva%20modalidad%20de%20fraude%20en%20redes%20sociales.pdf",
     "2025-06"),
    ("quintoelab_telarana_2026", "web/quintoelab_telarana.html",
     "Redes sociales, telaraña perfecta para enganchar a jóvenes con falsas promesas de empleo",
     "Quinto Elemento Lab / CLIP, serie El Algoritmo Reclutador",
     "https://quintoelab.org/project/redes-sociales-telarana-enganchar-jovenes-promesas-empleo-mexico-algoritmo-reclutador",
     "2026-10-01"),
    ("connectas_corredor_2025", "web/connectas_corredor.html",
     "Corredor de adiestramiento del narco",
     "El Universal / CONNECTAS",
     "https://especiales.eluniversal.com.mx/2025/corredor-adiestramiento-del-narco/",
     "2025-11-10"),
    ("insightcrime_cjng_2025", "web/insightcrime_cjng.html",
     "Campo de exterminio en México expone horrores del reclutamiento forzado del CJNG",
     "InSight Crime",
     "https://insightcrime.org/es/news/campo-exterminio-mexico-expone-horrores-reclutamiento-forzado-cjng/",
     "2025-03-25"),
    ("milenio_trabajos_falsos_2025", "web/milenio_trabajos_falsos.html",
     "Crimen organizado recluta con trabajos falsos, videojuegos y citas",
     "Milenio",
     "https://www.milenio.com/policia/crimen-organizado-recluta-con-trabajos-falsos-videojuegos-y-citas",
     "2025-11-10"),
]

# Documentos de los que solo se usa un rango de páginas y que necesitan reparación.
UNODC = (
    "unodc_glotip_2024_latam", "GLOTIP2024_BOOK.pdf",
    "Global Report on Trafficking in Persons 2024: secciones regionales de América Latina "
    "(Centroamérica y el Caribe; Norteamérica, incluye México; Sudamérica). En inglés",
    "UNODC (Oficina de las Naciones Unidas contra la Droga y el Delito)",
    "https://www.unodc.org/documents/data-and-analysis/glotip/2024/GLOTIP2024_BOOK.pdf",
    "2024-12",
)
UNODC_PAGINAS = range(127, 144)  # índices 0-based; páginas impresas 126–142
_FUENTE_ROTA = "OpenSans-Regular"
_FUENTE_GRAFICAS = "OpenSans"  # etiquetas y ejes de gráficas, con otro cifrado: se descartan
_TITULOS = {"eǀstice": "Justice", "ǝ": "w"}  # fuente Bitter-Medium de los títulos
_GLIFOS = {"E": "b", "[": "x", "\\": "y", "]": "z", "\u038b": "fi", "\u038c": "fl",
           "\u0201": "—", "\u0206": "’", "\u0209": "“", "\u020a": "”"}

# Párrafos de navegación, suscripción o publicidad que traen las páginas web.
_RUIDO_WEB = re.compile(
    r"suscr[ií]b|javascript|newsletter|bolet[ií]n de noticias|todos los derechos|"
    r"investigation and analysis|cookies|publicidad|s[ií]guenos|comparte esta",
    re.I,
)


def _reparar_glotip(texto: str) -> str:
    """En esa fuente las mayúsculas y la puntuación vienen desplazadas 29 posiciones
    ('7' → 'T', '\\x0f' → ',') y los dígitos en cirílico ('в' → '2')."""
    salida = []
    for c in texto:
        o = ord(c)
        if c in " -":
            salida.append(c)
        elif o < 32 or 37 <= o <= 58:
            salida.append(chr(o + 29))
        elif 0x430 <= o <= 0x439:  # а..й
            salida.append(chr(o - 0x400))
        else:
            salida.append(_GLIFOS.get(c, c))
    return "".join(salida)


def _mayuscula_intercalada(texto: str) -> str:
    """Una mayúscula en medio de una palabra en minúsculas también viene desplazada
    ("maMority" → "majority", "subseTuent" → "subsequent"). Se aplica por línea porque
    la letra puede caer en el borde entre dos fragmentos de texto."""
    return re.sub(r"(?<=[a-z])[D-\]](?=[a-z])", lambda m: chr(ord(m[0]) + 29), texto)


def _bloques_reparados(pagina: pymupdf.Page) -> list[str]:
    bloques = []
    for b in pagina.get_text("dict")["blocks"]:
        lineas = []
        for linea in b.get("lines", []):
            texto = "".join(
                _reparar_glotip(s["text"]) if s["font"] == _FUENTE_ROTA else s["text"]
                for s in linea["spans"]
                if s["font"] != _FUENTE_GRAFICAS
            )
            for malo, bueno in _TITULOS.items():
                texto = texto.replace(malo, bueno)
            lineas.append(_mayuscula_intercalada(texto))
        bloques.append(" ".join(lineas))
    return bloques


def _parrafos_pdf(ruta, paginas=None, reparar=False) -> list[str]:
    parrafos = []
    doc = pymupdf.open(ruta)
    for pagina in (doc[i] for i in (paginas or range(doc.page_count))):
        if reparar:
            textos = _bloques_reparados(pagina)
        else:
            textos = [b[4] for b in pagina.get_text("blocks") if b[6] == 0]  # 0 = texto
        for crudo in textos:
            texto = " ".join(crudo.split())
            texto = re.sub(r"(\w)- (\w)", r"\1\2", texto)  # palabras cortadas con guion
            if len(texto) >= 3 and not texto.isdigit():
                parrafos.append(texto)
    return _unir_lineas(parrafos)


def _unir_lineas(bloques: list[str]) -> list[str]:
    """Algunos PDFs (REDIM) traen cada renglón como bloque: se unen hasta fin de oración."""
    unidos: list[str] = []
    for b in bloques:
        if unidos and not re.search(r"[.!?:;\"”)]$", unidos[-1]) and len(unidos[-1]) < 1500:
            unidos[-1] = re.sub(r"(\w)-$", r"\1", unidos[-1]) + ("" if unidos[-1].endswith("-") else " ") + b
        else:
            unidos.append(b)
    return unidos


class _Parrafos(HTMLParser):
    def __init__(self):
        super().__init__()
        self.nivel, self.buffer, self.salida = 0, [], []

    def handle_starttag(self, tag, attrs):
        if tag in ("p", "h1", "h2", "h3", "blockquote", "li"):
            self.nivel += 1
            self.buffer = []

    def handle_endtag(self, tag):
        if tag in ("p", "h1", "h2", "h3", "blockquote", "li") and self.nivel:
            self.nivel -= 1
            texto = " ".join("".join(self.buffer).split())
            if len(texto) >= 40 and not _RUIDO_WEB.search(texto):
                self.salida.append(texto)

    def handle_data(self, data):
        if self.nivel:
            self.buffer.append(data)


def _parrafos_html(ruta) -> list[str]:
    p = _Parrafos()
    p.feed(ruta.read_text(encoding="utf-8", errors="replace"))
    vistos, unicos = set(), []
    for x in p.salida:  # las páginas repiten bloques (menús, pies)
        if x not in vistos:
            vistos.add(x)
            unicos.append(x)
    return unicos


def convertir() -> list[dict]:
    TEXTOS.mkdir(parents=True, exist_ok=True)
    catalogo = []
    for id_, archivo, titulo, fuente, url, fecha in DOCUMENTOS + [UNODC]:
        ruta = FUENTE / archivo
        if not ruta.exists():
            print(f"FALTA {ruta.relative_to(RAW)}; se omite {id_}")
            continue
        if ruta.suffix == ".html":
            parrafos = _parrafos_html(ruta)
        elif id_ == UNODC[0]:
            parrafos = _parrafos_pdf(ruta, UNODC_PAGINAS, reparar=True)
        else:
            parrafos = _parrafos_pdf(ruta)
        texto = "\n\n".join(parrafos)
        (TEXTOS / f"{id_}.txt").write_text(texto, encoding="utf-8")
        print(f"  {id_}: {len(texto):,} caracteres")
        catalogo.append({"id": id_, "titulo": titulo, "fuente": fuente, "url_fuente": url,
                         "fecha": fecha, "archivo": f"{id_}.txt"})
    escribir_csv(CATALOGO, ["id", "titulo", "fuente", "url_fuente", "fecha", "archivo"], catalogo)
    return catalogo


if __name__ == "__main__":
    convertir()
