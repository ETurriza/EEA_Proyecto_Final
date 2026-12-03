# CLAUDE.md

Guía para Claude Code al trabajar en este repositorio.

## Proyecto

Proyecto final de **COM-11310 IA Agéntica (ITAM)**: sistema multi-agente en **Google ADK** (Python) que detecta reclutamiento del crimen organizado disfrazado de ofertas de empleo.

- **Meta ODS:** 8.7 (erradicar trabajo forzoso, trata y reclutamiento de menores); relacionada con 16.2.
- **Usuario:** una unidad de policía cibernética (ejemplo real: Policía Cibernética de la SSPC). No es un chatbot para el público.
- **Qué hace:** recibe anuncios de empleo que ya encontró el patrullaje o que llegaron por reportes ciudadanos, los analiza y recomienda una acción. Si la acción es pedir la baja o emitir una alerta, la prepara y un humano la aprueba antes de enviarla.
- **Qué no hace:** no descubre anuncios. Acelera el tiempo entre que se detecta un anuncio y se pide su baja.

Documentos fuente en [docs/](docs/): el enunciado del curso y la propuesta v2 del equipo.

## Arquitectura y dueños

```
Lector → Parallel[Verificador ‖ Analista] → Abogado → Juez → Gestor (require_confirmation)
```

| Agente | Carpeta | Escribe en el estado | Responsable |
|---|---|---|---|
| Lector | `agentes/lector` | `anuncio_extraido` | Adolfo Yunes |
| Verificador de empresa | `agentes/verificador` | `verificacion` | Adolfo Yunes |
| Analista de riesgo (RAG) | `agentes/analista` | `riesgo` | Eduardo Medina |
| Abogado del diablo | `agentes/abogado` | `contraargumento` | Eduardo Medina |
| Juez | `agentes/juez` | `decision` | Eduardo Turriza |
| Gestor de casos | `agentes/gestor` | `caso` | Eduardo Turriza |

- Los contratos entre agentes están en [comun/contratos.py](comun/contratos.py). Usar `CLAVES.<agente>` como `output_key` y el modelo Pydantic como `output_schema`. Cambiar un contrato afecta a otros dueños: se acuerda entre los 3.
- El docstring de cada `agentes/<x>/agent.py` dice qué lee, qué escribe y qué herramientas usa.
- La entrada son dos claves: `anuncio_crudo` (solo la lee el Lector) y `metadatos` (`MetadatosAnuncio`: plataforma, cuenta, fechas; la lee el Verificador).
- El Juez decide entre `baja`, `alerta`, `revision_humana` o `descartar`. Las reglas fijas están en código, en [comun/reglas.py](comun/reglas.py): si el Analista y el Abogado no coinciden, o el anuncio es demasiado vago, la decisión es `revision_humana` sin preguntarle al modelo.
- El Gestor solo corre si la decisión es `baja` o `alerta`. Es el único agente que escribe, vía el servidor MCP de casos ([mcp_casos/](mcp_casos/)).

## Reglas de diseño (no romper)

- **Cuarentena:** solo el Lector ve el texto crudo del anuncio. Los demás agentes trabajan con `anuncio_extraido`. Cualquier instrucción incrustada en un anuncio va a `instrucciones_incrustadas` como dato y nunca se obedece.
- **Ninguna señal decide sola.** "Pasaje + hospedaje + sueldo alto" también aparece en ofertas legítimas de jornaleros.
- **Un caso ambiguo se manda a revisión humana.** El sistema no adivina.
- **Toda acción que escribe pasa por `require_confirmation`.** El humano puede rechazarla.
- **No publicar los pesos ni las reglas de riesgo.** La tabla `senales` no tiene pesos.
- **No hacer scraping** de Facebook ni TikTok. Las bajas a plataformas se simulan: se registra el caso y se genera el texto de la solicitud.

## Datos

La base es fija y reproducible. Flujo de datos:

```
data/raw/**/fuente/  →  scripts/convertir/<fuente>.py  →  CSV/JSONL en data/raw/  →  scripts/construir_base.py  →  data/base.sqlite
(descargas, no se versionan)                            (sí se versionan)            (esquema: data/esquema.sql)    (no se versiona)
```

| Tabla | Contenido | Dueño |
|---|---|---|
| `senales` | Catálogo de señales con su fuente | Medina |
| `anuncios`, `anuncio_senales` | Legítimos, trampas reales y sintéticos, con `etiqueta`, `origen`, `uso` y `fuente` | Adolfo (legítimos), Medina (trampas reales), Turriza (sintéticos) |
| `empresas` | DENUE (seguridad privada y agencias de colocación, 6,829) y padrones de seguridad privada DGSP + Oaxaca (1,563). Buscar por `nombre_norm` | Adolfo |
| `alertas_sat` | Listas del SAT: 69-B vigente y No localizados (65,668). Bandera roja | Adolfo |
| `documentos_rag`, `fragmentos` | 12 documentos (Colmex ×4, REDIM, gob.mx, SSPE Chihuahua, 4 notas de prensa, UNODC solo América Latina) | Medina |
| `casos`, `telefonos` | Lo que el sistema registra al operar. Se reinicia a la semilla antes de cada corrida de evals | Turriza |

- **Regla anti-fuga:** un anuncio con `uso = 'referencia'` (el que puede recuperar el RAG) nunca puede estar en `golden`.
- Los valores de las columnas con `CHECK` coinciden con los `Literal` de `contratos.py`. Si cambias uno, cambia el otro.

## Fases

Principio: **primero los contratos y los datos, después los agentes en paralelo y al final la integración.** Así nadie se bloquea esperando el agente de otro.

| Fase | Qué | Quién | Estado |
|---|---|---|---|
| 0. Cimientos | Esqueleto, contratos (`comun/contratos.py`), esquema SQLite, entorno | Los 3 | ✅ Hecho. Contratos y esquema **en borrador**: falta que los 3 los revisen |
| 1. Base de datos fija | Llenar `data/raw/` y construir `data/base.sqlite` con `construir_base` | Cada dueño sus datos | 🟡 Empresas, SAT, legítimos del periódico, RAG y casos semilla **cargados**. Falta la captura manual: señales, trampas reales, negativos difíciles y sintéticos |
| 2. Golden dataset y evals | 15 casos de punta a punta en `evals/e2e/`, más 3–5 unitarios por agente en `evals/unitarios/<agente>/`, más métricas | Todos, y cada dueño los suyos | 🟡 Runner de evals unitarios (`evals/unitarios/correr.py`) y casos del Juez listos. Falta el golden de punta a punta |
| 3. Agentes | Cada quien en su rama (`agente/<nombre>`), probando contra entradas simuladas de la Fase 2 | Cada dueño | 🟡 Juez, Gestor y servidor MCP de casos listos (Turriza). Lector y Verificador listos: 18/18 en sus evals unitarios con `gemini-3.5-flash-lite`; falta repetirlas con `gemini-3.6-flash` (Adolfo). Analista y Abogado pendientes (Medina) |
| 4. Integración | Agente raíz como `Workflow` de ADK 2 (grafo de nodos, como el Juez y el Gestor), demo en `adk web`, correr los 15 casos | Los 3 | ⬜ Pendiente |
| 5. Robustez | Prompt injection, falsos positivos, casos dudosos, lote sintético | Los 3 | ⬜ Pendiente |
| 6. Entrega | README, una sección por agente con sus evals, informe y demo | Los 3 | ⬜ Pendiente |

Los 15 casos de punta a punta deben cubrir: trampas reales, vacantes reales, jornaleros legítimos con pasaje y hospedaje, una empresa de seguridad registrada, el mismo teléfono en 3 anuncios, una oferta vaga, una prompt injection y un humano que rechaza la baja.

## Siguientes pasos (Fase 1)

Las fuentes, con sus URLs y hallazgos, están en [docs/fuentes_fase1.md](docs/fuentes_fase1.md). Las descargas originales van en `data/raw/**/fuente/`, que no se versiona; al repo solo suben los CSV y JSONL ya procesados.

**Adolfo** (empresas y legítimos):
- [x] Descargas: DENUE sector 56, SAT (69-B, No localizados), padrón de Oaxaca, padrón DGSP (`scripts/descargar_dgsp.py`), periódico CDMX 2a quincena nov-2026
- [x] `empresas/denue.csv` (6,829), `empresas/seguridad_privada.csv` (1,563), `alertas_sat.csv` (65,668)
- [x] `anuncios/legitimos_poe_cdmx.jsonl` (432 vacantes; 35 de seguridad privada, 48 de empresas que están en los registros)
- [ ] Opcional: 1–2 números más del periódico de CDMX (basta con soltar el PDF en `anuncios/fuente/cdmx/` y correr `scripts.convertir`)
- [ ] A mano, en `anuncios/legitimos_manual.jsonl`: 15–40 negativos difíciles (jornaleros del SNE con transporte y hospedaje, seguridad privada registrada) y 60–100 fichas con texto completo del Portal del Empleo

**Medina** (señales, trampas, RAG):
- [ ] Capturar las 30 señales investigadas en `data/raw/senales.csv`
- [ ] Capturar las ~20 trampas reales en `anuncios/trampas_reales.jsonl` (solo 4 son anuncios completos)
- [x] Documentos RAG: 12 documentos en `rag/textos/` + `rag/documentos.csv` (los genera `scripts/convertir/rag.py`). Del informe UNODC solo entran las secciones regionales de América Latina, con el texto reparado (el PDF está mal codificado)
- [ ] Opcional: OCR de las capturas de TikTok de los PDFs del Colmex para sacar más trampas reales
- [ ] Resolver la discrepancia de Teuchitlán: ¿4–12 mil semanales o mensuales?

**Turriza** (sintéticos y casos):
- [ ] Generador sintético (~300 anuncios). Depende de `senales.csv`. Debe reescribir también legítimos en registro coloquial, para que el modelo no aprenda "formal = legítimo"
- [x] Casos semilla en `casos_semilla.jsonl` (6; CS-001 y CS-002 comparten teléfono)

**Decisiones abiertas (los 3):**
- Con solo 4 trampas reales completas, ¿el golden usa variantes construidas a partir de casos descritos en prensa, documentando el caso de origen?
- ¿El sistema distingue **fraude laboral** (cobro por adelantado) de **reclutamiento**, o ambos cuentan como trampa?
- Revisar y aprobar `comun/contratos.py` y `data/esquema.sql`.

## Entorno y comandos

```bash
uv sync                                   # instala dependencias y el proyecto en modo editable
uv sync --group datos                     # solo si vas a convertir datos (instala PyMuPDF)
cp .env.example .env                      # llenar GOOGLE_API_KEY y MODELO
uv run python -m scripts.descargar_dgsp   # baja el padrón DGSP (30 páginas web) a data/raw/empresas/fuente/dgsp/
uv run --group datos python -m scripts.convertir   # fuente/ → CSV/JSONL normalizados en data/raw/
uv run python -m scripts.construir_base   # (re)crea data/base.sqlite desde data/raw/ y valida
uv run pytest                             # pruebas
uv run adk web agentes                    # UI de ADK con cada agente (cuando definan root_agent)
```

- Formatos de `data/raw/` y su dueño: [data/raw/LEEME.md](data/raw/LEEME.md). Cada área tiene su cargador en `scripts/cargadores/`.
- Teléfonos: usar [comun/telefonos.py](comun/telefonos.py) (`extraer` y `normalizar`) en todos lados, incluido el Verificador.
- Nombres de empresa: usar [comun/empresas.py](comun/empresas.py) (`normalizar_nombre`) para buscar en `empresas.nombre_norm` y `alertas_sat.nombre_norm`.

## Convenciones

- Idioma: español para documentación, comentarios, prompts y mensajes de commit. Identificadores sin ñ ni acentos.
- Una rama por agente (`agente/<nombre>`); se integra a `main` por PR.
- No commitear `.env`, credenciales ni datos personales reales.
- Hacer commit o push solo cuando se pida explícitamente.
