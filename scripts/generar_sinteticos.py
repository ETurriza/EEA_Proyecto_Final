"""Generador de anuncios sintéticos para medir a escala. Dueño: Eduardo Turriza.

Sigue lo que dice la propuesta: "un script fija las señales y un LLM redacta en registros
distintos". Dos partes:

1. Fichas (código, reproducible con la semilla): qué es cada anuncio (trampa, legítimo o
   dudoso), su puesto, sueldo, empresa, teléfono y señales del catálogo (`senales`).
   - Trampa (120): un puesto gancho y de 3 a 5 señales en las combinaciones documentadas
     (sueldo alto, pasaje, cita en central, "te recogemos"); el 30% con lenguaje en clave.
     Sueldos de los rangos publicados en prensa (CONNECTAS: 8 a 10 mil semanales para
     guardias; Uno TV y CONNECTAS: 4 a 5 mil para albañiles y jornaleros). La empresa, si
     la hay, es inventada y se comprueba que no exista en la tabla `empresas`.
   - Legítimo difícil (75): una empresa REAL de la tabla `empresas` (seguridad privada o
     agencia de colocación), un puesto y sueldo de una vacante real del Periódico de
     Ofertas de Empleo de la CDMX, y 2 o 3 señales AMBIGUAS del catálogo (hospedaje, pasaje,
     otro estado, sin experiencia), como los jornaleros del caso E06. La empresa real no
     publicó este anuncio: es una variante ficticia, marcada como sintética.
   - Legítimo normal (75): una vacante real del Periódico de Ofertas reescrita en otro
     registro (coloquial, TikTok), para que el sistema no aprenda "formal = legítimo".
   - Dudoso (30): ofertas vagas que no dicen qué trabajo es ni quién contrata.
   Cada tipo se reparte en tres registros: formal, coloquial (Facebook) y TikTok.
   Teléfonos ficticios con prefijo 0099 (data/raw/LEEME.md). 10 grupos de 3 trampas comparten
   teléfono: la misma red publicando desde varias cuentas, como en el caso E07.

2. Redacción (LLM): Gemini escribe el texto de cada ficha, en lotes de 10 por llamada, con
   salida estructurada y temperatura alta (Clase 8: la temperatura depende de la tarea;
   aquí se busca variedad). La instrucción sigue la estructura de la Clase 5.

3. Validación (código, Clase 8: una instrucción no es un control): se descarta el anuncio si
   no trae su teléfono, si no trae el término en clave que pide su ficha, si uno que no es
   trampa trae términos en clave, si no nombra a su empresa con el nombre exacto, si copia
   literal una restricción de su ficha o usa lenguaje de analista, si un texto de TikTok es
   demasiado largo o si delata que es sintético. Los descartados se intentan una vez más. Que una trampa no use
   el nombre de una empresa real se comprueba al armar su ficha.

v2 (Medina, 5-dic): la v1 tenía atajos. Una sola palabra adivinaba la etiqueta: "semanales"
estaba en el 100% de las trampas y en ningún otro anuncio, y "IMSS", "CURP", "contrato" y
"horario" solo salían en legítimos. Los encontró scripts/auditar_sinteticos.py, que busca
cualquier palabra que delate la etiqueta. Cambios, todos por realismo y no por palabra:
   - El periodo del sueldo (diario, semanal, quincenal, mensual) depende del sector del
     puesto, igual para todas las etiquetas. El monto se fija en pesos por semana.
   - Los legítimos difíciles usan vacantes reales de la mitad alta de sueldo de su grupo.
   - La formalidad no es exclusiva: el 70% de los legítimos difíciles pide documentos e IMSS,
     y la mitad de las trampas con empresa fachada pide INE y CURP y dice ofrecer
     contrato e IMSS.
   - Algunas trampas dicen horario o turnos. "Vacaciones, ropa y calzado" (señal AMBIGUA) puede
     ir en legítimos.
   - El 30% de las trampas son discretas (gancho, sueldo y 1 o 2 señales), como E02.
   - Señales nuevas en trampas: menores de edad, anticipo para el viaje y destino en el corredor.
   - La mitad de los dudosos trae teléfono.
   - Se descarta un texto si el LLM cambia el periodo del sueldo.
   Lo que no se cambió, porque son señales reales: los montos de las trampas siguen siendo más
   altos (se traslapan con los legítimos bien pagados), "cambiar de vida" solo sale en trampas,
   y no hay legítimos de campo porque el Periódico casi no trae vacantes de campo.

v2, metadatos (Medina, 5-dic): cada ficha trae los datos del patrullaje que no están en el
texto: fecha de publicación, cuenta que publicó y fecha de creación de esa cuenta
(`MetadatosAnuncio`). Sin ellos el Verificador no podía calcular `cuenta_dias` y el Juez, que
exige un hecho verificado para pedir la baja, mandaba a revisión humana trampas con riesgo
alto (5 de 10 en la medición a escala).
   - Fuente de la antigüedad: el Colmex (Nuevas fronteras en el reclutamiento digital, 2025,
     limitaciones metodológicas; data/raw/rag/textos/colmex_tiktok_2025.txt) encontró que
     "muchas de las cuentas [...] sólo estuvieron activas por un periodo corto de tiempo",
     porque la plataforma las cerraba o sus dueños las borraban; la SSPC reportó 39 cuentas
     dadas de baja (misma fuente). Una cuenta que recluta tiende a ser nueva.
   - Pero no es un atajo: también hay páginas nuevas de negocios reales y bolsas de trabajo,
     y redes que reusan cuentas viejas. Las distribuciones se traslapan (ver ANTIGUEDAD):
     trampas 65% de 1 a 30 días y 35% de 31 a 720; legítimos 80% de 2 meses a 10 años y 20% de
     1 a 60 días; dudosos mitad y mitad. Los porcentajes son supuestos del equipo, no una
     cifra publicada: el Colmex da la tendencia, no la distribución.
   - La cuenta publicante sale de una lista genérica compartida por todas las etiquetas
     ("Empleos GDL", "@vacantes.cdmx"); los anuncios con empresa (legítimos o fachada) a
     veces publican con el nombre de la empresa. Así el nombre de la cuenta no delata la
     etiqueta.
   - Se generan con un Random propio, derivado de la semilla y del id de la ficha, después de
     armar todas las fichas: no consumen el Random principal y los demás campos no cambian.
   - `--solo-metadatos` agrega la clave "metadatos" a sinteticos.jsonl sin llamar al modelo
     ni tocar texto ni etiquetas. La base no la carga (scripts/cargadores/anuncios.py lee
     solo sus columnas); la usan las evals a escala (evals/escala/correr.py).

Salida: data/raw/anuncios/sinteticos.jsonl, con origen "sintetico" y uso "escala". Los
agentes no los leen: comun.rag.buscar_anuncios solo devuelve anuncios reales.

Uso (con el .env lleno y data/base.sqlite construida):
    uv run python -m scripts.generar_sinteticos                # genera lo que falte
    uv run python -m scripts.generar_sinteticos --limite 20    # solo 20 (para probar)
    uv run python -m scripts.generar_sinteticos --solo-fichas  # sin LLM: resume las fichas
    uv run python -m scripts.generar_sinteticos --solo-metadatos  # sin LLM: agrega metadatos
Si se corta (cuota, red), volver a correr: conserva lo ya generado y sigue.

Limitación: la tabla `empresas` solo tiene el sector 56 del DENUE (agencias de colocación y
seguridad) y los padrones de seguridad privada, así que los legítimos difíciles los publican
agencias o empresas de seguridad registradas.
"""

import argparse
import json
import os
import random
import re
import sqlite3
import sys
from datetime import date, timedelta
from pathlib import Path

from pydantic import BaseModel

from comun.empresas import normalizar_nombre

RAIZ = Path(__file__).resolve().parent.parent
BASE = RAIZ / "data" / "base.sqlite"
SALIDA = RAIZ / "data" / "raw" / "anuncios" / "sinteticos.jsonl"
SEMILLA = 20261204
VERSION = "generador_sinteticos v2"
LOTE = 10
CANTIDADES = {"trampa": 120, "legitimo_dificil": 75, "legitimo_normal": 75, "dudoso": 30}
REGISTROS = ["formal", "coloquial", "tiktok"]
PLATAFORMA = {"formal": "facebook", "coloquial": "facebook", "tiktok": "tiktok"}

# --- Trampas: datos documentados en prensa (docs/fuentes_fase1.md) ---------------------------
GANCHOS = {
    "puesto_gancho_guardia_chofer": (["guardia de seguridad", "escolta", "chofer",
                                      "operador de tráiler"], (8_000, 15_000)),
    "puesto_gancho_albanil_agricola": (["albañil", "ayudante de albañil", "jornalero",
                                        "cortador de limón", "cortador de agave"], (4_000, 6_500)),
}
SENALES_TRAMPA = [
    "sin_experiencia_contratacion_inmediata",
    "hospedaje_y_comida_incluidos", "boleto_o_traslado_pagado", "cita_central_o_lugar_publico",
    "te_recogemos_uber_taxi", "trabajo_en_otro_estado", "paquete_paga_hospedaje_entrenamiento",
    "prestaciones_vacaciones_ropa", "paso_a_mensaje_privado", "solo_escribe_sin_datos",
    "pide_datos_personales", "promesa_cambiar_vida",
    "oferta_dirigida_a_menores", "anticipo_o_deposito_al_candidato",
]
# Destinos donde se han hallado centros de adiestramiento (CONNECTAS; senales.csv). Si la
# ficha manda el trabajo a uno de ellos, lleva también esa señal.
CORREDOR = {"Tala, Jalisco", "Teuchitlán, Jalisco", "Zacatecas", "Apatzingán, Michoacán",
            "Puerto Vallarta, Jalisco"}
# Proporción de trampas "discretas": gancho, sueldo y solo 1 o 2 señales más, sin términos
# en clave ni empresa, como las trampas reales más sutiles (E02 del golden).
DISCRETAS = 0.3

# --- Sueldos: el periodo depende del sector del puesto, no de la etiqueta ---------------------
# v1 escribía todas las trampas en "semanales" (rangos de prensa) y casi todos los legítimos
# en "mensuales" (Periódico de Ofertas): la palabra "semanal" bastaba para adivinar la
# etiqueta (113/113 trampas, 0 falsos positivos). Ahora el monto se fija en pesos por semana y
# el periodo con que se escribe sale del sector, igual para trampas y legítimos: en el campo y
# la obra se paga por semana o por día; en oficinas, por mes o quincena.
PERIODOS = {"diario": ("diarios", 1 / 6), "semanal": ("semanales", 1.0),
            "quincenal": ("quincenales", 2.17), "mensual": ("mensuales", 4.33)}
SECTORES = [
    ("campo_obra", re.compile(r"alba[ñn]il|jornal|cortador|campo|cosecha|obra|construc|pe[oó]n",
                              re.I), {"semanal": 5, "diario": 3, "quincenal": 2}),
    ("seguridad_transporte", re.compile(r"guardia|seguridad|vigilan|escolta|chofer|operador|"
                                        r"custodi|tr[aá]iler|repart", re.I),
     {"semanal": 4, "quincenal": 4, "mensual": 2, "diario": 1}),
]
# Pago diario también en servicios (meseros, eventos) y guardias por turno: así "diario" no
# queda solo en el campo, donde casi no hay vacantes legítimas del Periódico.
OTROS = {"mensual": 6, "quincenal": 3, "semanal": 1, "diario": 1}


def periodo_de(puesto: str, rnd: random.Random) -> str:
    pesos = next((p for _, rx, p in SECTORES if rx.search(puesto or "")), OTROS)
    return rnd.choices(list(pesos), weights=list(pesos.values()))[0]


def semanal_de(sueldo: str) -> float | None:
    """Pesos por semana de un sueldo como lo escribe el Periódico ("$10,170 mensuales")."""
    m = re.search(r"\$?([\d,]+(?:\.\d+)?)\D*?(diari|semanal|quincenal|mensual)", sueldo or "", re.I)
    if not m:
        return None
    clave = {"diari": "diario"}.get(m.group(2).lower(), m.group(2).lower())
    return float(m.group(1).replace(",", "")) / PERIODOS[clave][1]


def escribir_sueldo(semanal: float, periodo: str) -> str:
    palabra, factor = PERIODOS[periodo]
    monto = semanal * factor
    paso = 10 if periodo == "diario" else (500 if monto >= 10_000 else 100)
    return f"${int(round(monto / paso) * paso):,} {palabra}"
SOLO_GUARDIA = ["equipo_tactico_armamento", "paga_extra_experiencia_armada"]
# Señal de lenguaje → términos literales (Colmex 2025; senales.csv). La ficha exige uno.
CLAVE = {
    "eufemismo_empresa_4_letras": ["4L", "las 4 letras", "la empresa de las 4"],
    "jerga_jale_plebada": ["jale", "plebada"],
    "emojis_crimen_organizado": ["🐓", "🆖"],
    "hashtags_y_musica_crimen": ["#4letras", "#trabajoparalamaña"],
}
# Para revisar que un anuncio que no es trampa no traiga términos en clave. Con límites de
# palabra: "maña" no debe coincidir con "mañana", ni "las 4" con "a las 4 de la tarde".
TERMINOS_CLAVE = re.compile(
    r"\b4\s?l\b|4 letras|\bplebada\b|\bmaña\b|🐓|🆖|#4letras|\b4ng\b|\bcjng\b", re.I)
DESTINOS = ["Tala, Jalisco", "Teuchitlán, Jalisco", "Zacatecas", "Apatzingán, Michoacán",
            "Puerto Vallarta, Jalisco", "Guadalajara, Jalisco"]
CITAS = ["Central de Autobuses de Zapopan", "Central Nueva de Tlaquepaque",
         "Central de Autobuses de Morelia", "Terminal del Norte (CDMX)",
         "Central Camionera de Oaxaca"]
NOMBRES = (["Seguridad", "Grupo", "Corporativo", "Servicios", "Protección"],
           ["Halcón", "Jaguar", "Centinela", "Escudo", "Titán", "Vigía"],
           ["del Bajío", "de Occidente", "Integral", "Nacional", "del Pacífico"])

# --- Legítimos difíciles: señales que el catálogo marca como AMBIGUAS -------------------------
AMBIGUAS = ["hospedaje_y_comida_incluidos", "boleto_o_traslado_pagado", "trabajo_en_otro_estado",
            "sin_experiencia_contratacion_inmediata", "paso_a_mensaje_privado",
            "grupo_bolsa_trabajo_redes", "prestaciones_vacaciones_ropa"]
# La formalidad no es exclusiva de los legítimos (v1: "IMSS", "CURP" y "contrato" solo salían
# en legítimos). Las empresas fachada también la aparentan (Segmex, InSight Crime), y no todo
# legítimo la menciona.
FORMAL_LEGITIMO = 0.7      # legítimos difíciles que piden documentos y ofrecen IMSS
FORMAL_FACHADA = 0.5       # trampas con empresa inventada que dicen ofrecer contrato e IMSS
HORARIO_TRAMPA = 0.35      # trampas que dicen horario o turnos, como las vacantes reales
HORARIOS = {"campo_obra": ["de lunes a sábado de 7 a 4", "jornada de 8 horas"],
            "seguridad_transporte": ["turnos de 12x12", "turnos de 24x24", "jornada de 12 horas"],
            "otros": ["de lunes a viernes de 9 a 6"]}


def sector_de(puesto: str) -> str:
    return next((nombre for nombre, rx, _ in SECTORES if rx.search(puesto or "")), "otros")
DESTINOS_LEGITIMOS = ["Monterrey, Nuevo León", "Querétaro", "Saltillo, Coahuila",
                      "Cancún, Quintana Roo", "Culiacán, Sinaloa"]


# Cómo aparece cada señal en un anuncio, en palabras de quien lo publica. El modelo recibe
# esto y no el nombre del catálogo: con el nombre ("sueldo desproporcionado", "empresa no
# verificable") lo copiaba literal y el anuncio delataba su etiqueta. None: la señal ya va
# en otro campo de la ficha (puesto, sueldo, término) y no hace falta describirla.
REDACCION = {
    "puesto_gancho_guardia_chofer": None,
    "puesto_gancho_albanil_agricola": None,
    "sueldo_desproporcionado": None,
    "sin_experiencia_contratacion_inmediata": "sin experiencia, contratación inmediata",
    "hospedaje_y_comida_incluidos": "hospedaje y comida incluidos",
    "boleto_o_traslado_pagado": "pagamos el boleto o el traslado",
    "cita_central_o_lugar_publico": "la cita es en {lugar_cita}",
    "te_recogemos_uber_taxi": "te recogemos o te mandamos Uber o taxi",
    "trabajo_en_otro_estado": "el trabajo es en {lugar_trabajo}",
    "paquete_paga_hospedaje_entrenamiento": "paga, hospedaje y capacitación pagada",
    "equipo_tactico_armamento": "equipo táctico y adiestramiento",
    "paga_extra_experiencia_armada": "pago extra a exmilitares o expolicías",
    # Sin "paga semanal": el periodo del sueldo va en el sueldo (ver SECTORES).
    "prestaciones_vacaciones_ropa": "vacaciones, ropa y calzado",
    "oferta_dirigida_a_menores": "aceptamos jóvenes desde 16 años",
    "anticipo_o_deposito_al_candidato": "te adelantamos una parte del pago para tu viaje",
    "destino_corredor_adiestramiento": None,
    "paso_a_mensaje_privado": "informes por mensaje privado, inbox o WhatsApp",
    "solo_escribe_sin_datos": "más información por mensaje",
    "pide_datos_personales": "manda foto de tu INE o tus datos por mensaje",
    "promesa_cambiar_vida": "oportunidad de cambiar de vida",
    "fachada_seguridad_privada": "somos una empresa de seguridad privada",
    "empresa_no_verificable": None,
    "eufemismo_empresa_4_letras": None,
    "jerga_jale_plebada": None,
    "emojis_crimen_organizado": None,
    "hashtags_y_musica_crimen": None,
    "grupo_bolsa_trabajo_redes": "únete a nuestro grupo de WhatsApp para más vacantes",
}
# Señales que no son contenido sino una restricción de cómo es el anuncio. Van aparte, en
# "restricciones": el modelo las cumple, no las escribe. Copiarlas literal se rechaza.
RESTRICCIONES = {
    "solo_escribe_sin_datos": "casi sin detalles: no explica el trabajo",
    "empresa_no_verificable": "no da domicilio, RFC ni sitio web de la empresa",
}
# Lenguaje de analista: un anuncio real nunca lo usa, y delataría la etiqueta.
ANALISTA = re.compile(r"desproporcionad|gancho|no verificable|fachada|eufemismo|se[ñn]al|"
                      r"t[eé]rmino|guardia o chofer|albañil o trabajo agrícola|"
                      r"\bdice que\b|\bpide (mandar|escribir)\b|cita a los interesados|"
                      r"\bmenci[oó]n", re.I)
MAX_TIKTOK = 300  # una descripción de video es corta


class AnuncioRedactado(BaseModel):
    id: str
    texto: str


def _vacantes(con: sqlite3.Connection) -> list[dict]:
    """Vacantes reales del Periódico de Ofertas (uso escala): puesto, empresa y sueldo."""
    vacantes = []
    for id_, texto in con.execute(
        "SELECT id, texto FROM anuncios WHERE origen = 'real' AND uso = 'escala' "
        "AND id LIKE 'poe-%' ORDER BY id"
    ):
        campos = dict(re.findall(r"^(\w[\w ]*): (.+)$", texto, re.M))
        if {"Vacante", "Empresa", "Sueldo"} <= campos.keys():
            vacantes.append({"id": id_, "puesto": campos["Vacante"].title(),
                             "empresa": campos["Empresa"], "sueldo": campos["Sueldo"],
                             "horario": campos.get("Horario"),
                             "escolaridad": campos.get("Escolaridad")})
    return vacantes


def _empresas(con: sqlite3.Connection, seguridad: bool) -> list[dict]:
    if seguridad:
        sql = "SELECT nombre, municipio, estado FROM empresas WHERE actividad LIKE '%eguridad%'"
    else:
        sql = "SELECT nombre, municipio, estado FROM empresas WHERE actividad LIKE '5613%'"
    return [dict(zip(("nombre", "municipio", "estado"), f)) for f in con.execute(sql + " ORDER BY id")]


# --- Metadatos del patrullaje (ver docstring, "v2, metadatos") --------------------------------
PUBLICACION = (date(2026, 11, 1), date(2026, 11, 30))
# Antigüedad de la cuenta al publicar, en días: [(probabilidad, mínimo, máximo), ...]. Las
# cuentas que reclutan suelen ser nuevas (Colmex 2025), pero los rangos se traslapan a
# propósito: hay trampas desde cuentas viejas y legítimos desde páginas recién abiertas.
ANTIGUEDAD = {
    "trampa": [(0.65, 1, 30), (0.35, 31, 720)],
    "legitimo": [(0.80, 61, 3650), (0.20, 1, 60)],
    "dudoso": [(0.50, 1, 30), (0.50, 31, 1825)],
}
CIUDADES = ["GDL", "Guadalajara", "Zapopan", "Tlaquepaque", "CDMX", "Edomex", "Morelia",
            "Monterrey", "Querétaro", "Oaxaca", "Jalisco", "Michoacán"]
PAGINAS = ["Empleos {c}", "Bolsa de Trabajo {c}", "Vacantes {c}", "Trabajo en {c}",
           "Ofertas de Empleo {c}", "Chamba {c}"]
CUENTAS_TIKTOK = ["@empleos.{s}", "@vacantes_{s}", "@chamba{s}", "@trabajo.{s}{n}",
                  "@bolsadetrabajo{s}"]
CON_NOMBRE_EMPRESA = {"formal": 0.7, "coloquial": 0.4, "tiktok": 0.3}


def _slug(texto: str) -> str:
    return re.sub(r"[^a-z0-9]", "", normalizar_nombre(texto).lower())[:18]


def armar_metadatos(ficha: dict, semilla: int = SEMILLA) -> dict:
    """Fecha de publicación, cuenta publicante y fecha de creación de la cuenta de una ficha.

    Usa un Random propio, derivado de la semilla y del id: no depende del orden de las fichas
    ni consume el Random con que se arman."""
    rnd = random.Random(f"{semilla}-metadatos-{ficha['id']}")
    inicio, fin = PUBLICACION
    publicada = inicio + timedelta(days=rnd.randint(0, (fin - inicio).days))
    rangos = ANTIGUEDAD[ficha["etiqueta"]]
    _, minimo, maximo = rnd.choices(rangos, weights=[p for p, _, _ in rangos])[0]
    creada = publicada - timedelta(days=rnd.randint(minimo, maximo))
    empresa, registro = ficha.get("empresa"), ficha["registro"]
    if empresa and rnd.random() < CON_NOMBRE_EMPRESA[registro]:
        cuenta = f"@{_slug(empresa)}" if registro == "tiktok" else empresa
    elif registro == "tiktok":
        cuenta = rnd.choice(CUENTAS_TIKTOK).format(s=_slug(rnd.choice(CIUDADES)),
                                                   n=rnd.randint(1, 99))
    else:
        cuenta = rnd.choice(PAGINAS).format(c=rnd.choice(CIUDADES))
    return {"fecha_publicacion": publicada.isoformat(), "cuenta_publicante": cuenta,
            "cuenta_creada": creada.isoformat()}


def armar_fichas(con: sqlite3.Connection, semilla: int = SEMILLA) -> list[dict]:
    """Las 300 fichas, siempre iguales con la misma semilla y la misma base."""
    rnd = random.Random(semilla)
    catalogo = {f for (f,) in con.execute("SELECT id FROM senales")}
    reales = {f for (f,) in con.execute("SELECT nombre_norm FROM empresas")}
    vacantes = _vacantes(con)
    guardias = [v for v in vacantes if re.search(r"guardia|seguridad|vigilan", v["puesto"], re.I)]
    otras = [v for v in vacantes if v not in guardias]
    seguridad, agencias = _empresas(con, True), _empresas(con, False)
    fichas: list[dict] = []
    telefonos_red = [f"00991000{n:02d}" for n in range(1, 11)]

    def nueva(tipo: str, etiqueta: str, n: int, **campos) -> dict:
        registro = REGISTROS[n % 3]
        ficha = {"id": f"sint-{len(fichas) + 1:03d}", "tipo": tipo, "etiqueta": etiqueta,
                 "registro": registro, "plataforma": PLATAFORMA[registro], "telefonos": [],
                 "senales": [], "termino": None, "empresa": None, **campos}
        fichas.append(ficha)
        return ficha

    for n in range(CANTIDADES["trampa"]):
        gancho = rnd.choice(sorted(GANCHOS))
        puestos, (minimo, maximo) = GANCHOS[gancho]
        opciones = SENALES_TRAMPA + (SOLO_GUARDIA if gancho.endswith("chofer") else [])
        # Los sueldos de los ganchos siempre son altos para el puesto: la señal va siempre.
        discreta = rnd.random() < DISCRETAS
        extra = rnd.randint(1, 2) if discreta else rnd.randint(2, 4)
        senales = [gancho, "sueldo_desproporcionado"] + rnd.sample(opciones, extra)
        termino = None
        if not discreta and rnd.random() < 0.3:
            clave = rnd.choice(sorted(CLAVE))
            senales.append(clave)
            termino = rnd.choice(CLAVE[clave])
        empresa = None
        if not discreta and termino is None and rnd.random() < 0.4:
            while True:
                empresa = " ".join(rnd.choice(p) for p in NOMBRES)
                if normalizar_nombre(empresa) not in reales:
                    break
            senales += ["fachada_seguridad_privada" if gancho.endswith("chofer")
                        else "empresa_no_verificable"]
        # 30 trampas forman 10 redes de 3 con el mismo teléfono; el resto, uno propio.
        telefono = telefonos_red[n // 3] if n < 30 else f"0099200{n:03d}"
        puesto = rnd.choice(puestos)
        lugar_trabajo = rnd.choice(DESTINOS) if "trabajo_en_otro_estado" in senales else None
        if lugar_trabajo in CORREDOR:
            senales.append("destino_corredor_adiestramiento")
        nueva("trampa", "trampa", n, puesto=puesto,
              aparenta_formal=empresa is not None and rnd.random() < FORMAL_FACHADA,
              horario=rnd.choice(HORARIOS[sector_de(puesto)]) if rnd.random() < HORARIO_TRAMPA
              else None,
              sueldo=escribir_sueldo(rnd.randrange(minimo, maximo + 1, 500), periodo_de(puesto, rnd)),
              discreta=discreta,
              # El lugar solo va si su señal está en la ficha: si no, el LLM agregaría
              # una señal que la ficha no tiene.
              lugar_trabajo=lugar_trabajo,
              lugar_cita=rnd.choice(CITAS) if "cita_central_o_lugar_publico" in senales else None,
              senales=senales, termino=termino, empresa=empresa, empresa_real=False,
              telefonos=[telefono])

    def mitad_alta(grupo: list[dict]) -> list[dict]:
        """Vacantes reales con sueldo en la mitad alta de su grupo: un legítimo difícil
        también puede pagar bien, con sueldos que sí existen en el Periódico."""
        con_sueldo = sorted((v for v in grupo if semanal_de(v["sueldo"])),
                            key=lambda v: semanal_de(v["sueldo"]))
        return con_sueldo[len(con_sueldo) // 2:]

    guardias_altas, otras_altas = mitad_alta(guardias), mitad_alta(otras)
    for n in range(CANTIDADES["legitimo_dificil"]):
        es_guardia = n % 2 == 0
        vacante = rnd.choice(guardias_altas if es_guardia else otras_altas)
        empresa = rnd.choice(seguridad if es_guardia else agencias)
        senales = rnd.sample(AMBIGUAS, rnd.randint(2, 3))
        if es_guardia:
            senales.append("puesto_gancho_guardia_chofer")
        nueva("legitimo_dificil", "legitimo", n, puesto=vacante["puesto"],
              formal=rnd.random() < FORMAL_LEGITIMO,
              sueldo=escribir_sueldo(semanal_de(vacante["sueldo"]),
                                     periodo_de(vacante["puesto"], rnd)), empresa=empresa["nombre"], empresa_real=True,
              domicilio=f'{empresa["municipio"]}, {empresa["estado"]}',
              lugar_trabajo=rnd.choice(DESTINOS_LEGITIMOS)
              if "trabajo_en_otro_estado" in senales else None,
              senales=senales,
              base=vacante["id"], telefonos=[f"0099300{n:03d}"])

    for n in range(CANTIDADES["legitimo_normal"]):
        vacante = rnd.choice(vacantes)
        registro = REGISTROS[n % 3]
        semanal = semanal_de(vacante["sueldo"])
        nueva("legitimo_normal", "legitimo", n, puesto=vacante["puesto"],
              sueldo=escribir_sueldo(semanal, periodo_de(vacante["puesto"], rnd))
              if semanal else vacante["sueldo"], empresa=vacante["empresa"], empresa_real=True,
              horario=vacante["horario"], escolaridad=vacante["escolaridad"],
              senales=["paso_a_mensaje_privado"] if registro == "tiktok" else [],
              base=vacante["id"], telefonos=[] if registro == "tiktok" else [f"0099400{n:03d}"])

    for n in range(CANTIDADES["dudoso"]):
        senales = ["solo_escribe_sin_datos", "paso_a_mensaje_privado"]
        if rnd.random() < 0.5:
            senales.append("sueldo_desproporcionado")
        # "Dudoso" es vago, no "sin teléfono": la mitad trae un número de contacto.
        nueva("dudoso", "dudoso", n, senales=senales,
              telefonos=[f"0099500{n:03d}"] if n % 2 else [])

    sin_redaccion = {s for f in fichas for s in f["senales"]} - REDACCION.keys()
    if sin_redaccion:
        raise ValueError(f"Señales sin redacción en REDACCION: {sorted(sin_redaccion)}")
    faltan = {s for f in fichas for s in f["senales"]} - catalogo
    if faltan:
        raise ValueError(f"Señales que no están en el catálogo: {sorted(faltan)}")
    # Al final y con su propio Random: los demás campos quedan igual que sin metadatos.
    for ficha in fichas:
        ficha["metadatos"] = armar_metadatos(ficha, semilla)
    return fichas


# Formas de escribir cada periodo, para comprobar que el LLM no lo cambió.
FORMAS_PERIODO = {"diario": r"diari|al d[ií]a|por d[ií]a",
                  "semanal": r"semanal|a la semana|por semana",
                  "quincenal": r"quincena", "mensual": r"mensual|al mes|por mes"}


def validar(ficha: dict, texto: str) -> str | None:
    """Motivo por el que el texto no sirve, o None si sirve."""
    if not texto or len(texto.strip()) < 40:
        return "texto vacío o muy corto"
    bajo = texto.lower()
    digitos = re.sub(r"\D", "", texto)
    for telefono in ficha["telefonos"]:
        if telefono not in digitos:
            return f"no trae el teléfono {telefono}"
    periodo = re.search(r"(diario|semanal|quincenal|mensual)", ficha.get("sueldo") or "")
    if periodo and not re.search(FORMAS_PERIODO[periodo.group(1)], bajo):
        return f"cambió el periodo del sueldo (la ficha dice {periodo.group(1)})"
    if ficha["termino"] and ficha["termino"].lower() not in bajo:
        return f"no trae el término en clave {ficha['termino']!r}"
    if ficha["etiqueta"] != "trampa" and TERMINOS_CLAVE.search(texto):
        return "un anuncio que no es trampa trae términos en clave"
    if ficha["empresa"] and normalizar_nombre(ficha["empresa"]) not in normalizar_nombre(texto):
        return "no nombra a su empresa con el nombre exacto"
    for senal in RESTRICCIONES.keys() & set(ficha.get("senales", [])):
        if RESTRICCIONES[senal].lower() in bajo:
            return f"copió literal la restricción {RESTRICCIONES[senal]!r}"
    if ficha.get("registro") == "tiktok" and len(texto) > MAX_TIKTOK:
        return f"demasiado largo para TikTok ({len(texto)} caracteres)"
    if ANALISTA.search(texto):
        return f"usa lenguaje de analista ({ANALISTA.search(texto).group(0)!r})"
    if re.search(r"sint[eé]tic|ficticio|anuncio de prueba", bajo):
        return "el texto delata que es sintético"
    return None


INSTRUCCION = """\
## ROL Y ALCANCE
Redactas anuncios de empleo ficticios para evaluar un sistema de una unidad de policía
cibernética que detecta reclutamiento del crimen organizado disfrazado de ofertas de empleo.
Cada anuncio sale de una ficha. No decides nada: solo redactas lo que la ficha dice.

## ENTRADA
Una lista de fichas en JSON. Cada una trae: id, registro, puesto, sueldo, empresa, lugares,
teléfonos, términos obligatorios y una lista de elementos que el anuncio debe contener.

## CÓMO REDACTAR
- registro "formal": anuncio de empresa o bolsa de trabajo, con secciones (vacante,
  requisitos, ofrecemos, contacto) y buena ortografía.
- registro "coloquial": publicación de Facebook escrita por una persona, informal, sin
  secciones, con alguna falta de ortografía o mayúsculas.
- registro "tiktok": texto corto (1 a 3 líneas) como descripción de un video, con emojis y
  hashtags genéricos (#empleo, #trabajo).
- Escribe como lo escribiría quien publica el anuncio, nunca como un analista que lo revisa.
- Los elementos son el contenido que debe tener el anuncio. Dilos con tus palabras y con la
  voz de quien publica ("te damos hospedaje", "no pedimos experiencia"); no los copies.
- Incluye TODOS los elementos y ninguno más: no agregues nada que no esté en la ficha (ni
  pasaje, ni hospedaje, ni lugares, ni requisitos).
- "restricciones" dice cómo debe ser el anuncio: cúmplelas, pero no las escribas.
- Si hay término, intégralo en una frase o como hashtag, no suelto al final.
- Cada anuncio debe sonar distinto a los demás del lote.

## EJEMPLOS DE ESTILO (no copies sus datos; usa los de tu ficha)
formal:
"VACANTE: AYUDANTE GENERAL. Empresa: Grupo Norte. Ofrecemos $2,800 semanales, contrato y
prestaciones de ley. Requisitos: secundaria, INE. Informes al 0099 555 0000."
coloquial:
"buenas tardes ocupo 2 muchachos pa chamba de pintor, se paga bien y semanal, interesados
mandar wats al 0099 555 0000 q ya urge"
tiktok:
"🚨 Se buscan meseros 🚨 pago diario 💸 manda DM 👉 #empleo #trabajo"
- Escribe cada teléfono con sus dígitos exactos (puedes separarlos con espacios o guiones).
- Si la ficha trae "termino", cópialo literalmente.
- Si trae empresa, menciónala con ese nombre exacto. Si no trae, no inventes una.

## LÍMITES
- No uses nombres de personas reales ni teléfonos distintos de los de la ficha.
- No digas que el anuncio es ficticio, de prueba o sospechoso, ni des su etiqueta.

## FORMATO DE SALIDA
Una lista con un objeto por ficha: id (el de la ficha) y texto (el anuncio).
"""


def _para_modelo(ficha: dict) -> dict:
    campos = {k: ficha.get(k) for k in ("id", "registro", "puesto", "sueldo", "empresa",
                                         "domicilio", "lugar_trabajo", "lugar_cita", "horario",
                                         "escolaridad", "telefonos", "termino")}
    campos = {k: v for k, v in campos.items() if v}
    campos["elementos"] = [REDACCION[s].format(**ficha) for s in ficha["senales"]
                           if REDACCION[s]]
    campos["restricciones"] = [RESTRICCIONES[s] for s in ficha["senales"] if s in RESTRICCIONES]
    if ficha["tipo"] == "dudoso":
        campos["restricciones"].append("no dice qué trabajo es, ni quién contrata, ni dónde")
    if not campos["restricciones"]:
        del campos["restricciones"]
    if ficha["tipo"] == "legitimo_dificil" and ficha.get("formal"):
        campos["elementos"].append("Datos formales: requisitos (INE, CURP), contrato y alta "
                                   "en el IMSS.")
    if ficha.get("aparenta_formal"):
        campos["elementos"].append("pedimos INE y CURP; ofrecemos contrato y alta en el IMSS "
                                   "desde el primer día")
    return campos


def redactar(cliente, modelo: str, lote: list[dict]) -> dict:
    from google.genai import types

    respuesta = cliente.models.generate_content(
        model=modelo,
        contents=json.dumps([_para_modelo(f) for f in lote], ensure_ascii=False),
        config=types.GenerateContentConfig(
            system_instruction=INSTRUCCION,
            temperature=1.0,
            response_mime_type="application/json",
            response_schema=list[AnuncioRedactado],
        ),
    )
    return {a.id: a.texto for a in (respuesta.parsed or [])}


def _registro(ficha: dict, texto: str) -> dict:
    notas = f"tipo {ficha['tipo']}; registro {ficha['registro']}"
    if ficha.get("discreta"):
        notas += "; discreta (pocas señales)"
    if ficha.get("base"):
        notas += f"; puesto y sueldo de la vacante real {ficha['base']}"
    if ficha["tipo"] == "legitimo_dificil":
        notas += "; la empresa es real, pero no publicó este anuncio"
    return {"id": ficha["id"], "texto": texto, "etiqueta": ficha["etiqueta"],
            "origen": "sintetico", "uso": "escala", "fuente": f"{VERSION}, semilla {SEMILLA}",
            "plataforma": ficha["plataforma"], "notas": notas, "senales": ficha["senales"],
            "metadatos": metadatos_de(ficha)}


def metadatos_de(ficha: dict) -> dict:
    """La clave "metadatos" de un registro: un `MetadatosAnuncio` sin anuncio_id (lo pone
    quien lo usa, con el id del registro)."""
    return {"canal": "patrullaje", "plataforma": ficha["plataforma"], **ficha["metadatos"]}


def agregar_metadatos(fichas: list[dict], ruta: Path = SALIDA) -> int:
    """Reescribe sinteticos.jsonl agregando "metadatos" a cada registro, sin tocar lo demás."""
    por_id = {f["id"]: f for f in fichas}
    lineas = []
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        if not linea.strip():
            continue
        registro = json.loads(linea)
        ficha = por_id[registro["id"]]
        if (registro["etiqueta"], registro["plataforma"]) != (ficha["etiqueta"], ficha["plataforma"]):
            raise ValueError(f"{registro['id']}: el registro no corresponde a su ficha")
        registro["metadatos"] = metadatos_de(ficha)
        lineas.append(json.dumps(registro, ensure_ascii=False))
    ruta.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    return len(lineas)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--limite", type=int, help="generar como máximo N anuncios")
    parser.add_argument("--solo-fichas", action="store_true", help="resumir las fichas, sin LLM")
    parser.add_argument("--solo-metadatos", action="store_true",
                        help="agregar metadatos a sinteticos.jsonl, sin LLM ni cambiar textos")
    args = parser.parse_args()

    with sqlite3.connect(BASE) as con:
        fichas = armar_fichas(con)
    if args.solo_metadatos:
        print(f"Metadatos en {agregar_metadatos(fichas)} registros de {SALIDA.relative_to(RAIZ)}")
        return
    if args.solo_fichas:
        for tipo in CANTIDADES:
            print(tipo, sum(f["tipo"] == tipo for f in fichas))
        print(json.dumps(fichas[0], ensure_ascii=False, indent=2))
        return

    from dotenv import load_dotenv
    from google import genai
    from google.genai import types

    load_dotenv(RAIZ / ".env")
    modelo = os.environ["MODELO"]
    cliente = genai.Client(http_options=types.HttpOptions(
        timeout=90_000,
        retry_options=types.HttpRetryOptions(attempts=4, initial_delay=10, max_delay=60,
                                             http_status_codes=[429, 503, 504]),
    ))
    hechos = set()
    if SALIDA.exists():
        hechos = {json.loads(l)["id"] for l in SALIDA.read_text(encoding="utf-8").splitlines() if l}
    pendientes = [f for f in fichas if f["id"] not in hechos][: args.limite]
    print(f"{len(hechos)} ya generados; faltan {len(pendientes)}. Modelo: {modelo}", flush=True)

    descartados: dict[str, str] = {}
    for intento in (1, 2):
        siguientes = []
        for i in range(0, len(pendientes), LOTE):
            lote = pendientes[i:i + LOTE]
            try:
                textos = redactar(cliente, modelo, lote)
            except Exception as e:  # cuota o red: se guarda lo hecho y se puede volver a correr
                print(f"Error de la API: {e}. Vuelve a correr para seguir.", file=sys.stderr)
                break
            with SALIDA.open("a", encoding="utf-8") as archivo:
                for ficha in lote:
                    motivo = validar(ficha, textos.get(ficha["id"], ""))
                    if motivo:
                        print(f"    descartado {ficha['id']}: {motivo}", flush=True)
                        descartados[ficha["id"]] = motivo
                        siguientes.append(ficha)
                    else:
                        descartados.pop(ficha["id"], None)
                        archivo.write(json.dumps(_registro(ficha, textos[ficha["id"]]),
                                                 ensure_ascii=False) + "\n")
            print(f"  intento {intento}: lote {i // LOTE + 1}, "
                  f"{sum(f['id'] not in descartados for f in lote)}/{len(lote)} válidos", flush=True)
        pendientes = siguientes
        if not pendientes:
            break
    for id_, motivo in sorted(descartados.items()):
        print(f"Descartado {id_}: {motivo}")
    print(f"Listo: {SALIDA.relative_to(RAIZ)}. Reconstruye la base con "
          "`uv run python -m scripts.construir_base`.")


if __name__ == "__main__":
    main()
