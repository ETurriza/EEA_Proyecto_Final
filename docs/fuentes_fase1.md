# Fuentes de datos: Fase 1

Investigación hecha el 25-nov-2026. Las URLs se abrieron y revisaron salvo las marcadas como **no verificado**. Sirve como referencia para llenar `data/raw/`.

## Estado al 26-nov-2026 (qué se descargó y se cargó)

| Fuente | Resultado en la base |
|---|---|
| DENUE sector 56 | 6,829 empresas (SCIAN 5613* colocación, 5616* seguridad) |
| Padrón DGSP (30 páginas web) | 1,465 empresas de seguridad con autorización federal |
| Padrón de seguridad de Oaxaca (PDF) | 98 autorizaciones estatales |
| SAT 69-B + No localizados | 65,668 registros (69-B solo "Presunto" y "Definitivo") |
| Periódico de Ofertas CDMX, 2a quincena nov-2026 | 432 vacantes legítimas |
| RAG: Colmex ×4, REDIM, gob.mx, SSPE Chihuahua, Quinto Elemento, CONNECTAS, InSight Crime, Milenio, UNODC (solo América Latina) | 12 documentos |

**Descartados:**
- **Lista AFAC** (`listado-empresas-seguridad-autorizados-vigentes-nov23…pdf`): no es el padrón de la DGSP. Es la lista de acreditaciones para seguridad **aeroportuaria** de la Agencia Federal de Aviación Civil, con vigencias vencidas en 2024. El padrón DGSP la cubre.

**Parcial:** del **UNODC GLOTIP 2024** solo entran las secciones regionales de América Latina (págs. impresas 126–142): Centroamérica y el Caribe, Norteamérica (México aparece agregado con Canadá y EUA; no hay sección propia de México) y Sudamérica. El PDF tiene una fuente mal codificada ("0exico", "7he", números en cirílico); `scripts/convertir/rag.py` la repara y descarta las etiquetas de las gráficas.

---

## 1. Registro de empresas (Adolfo): tabla `empresas`

| Fuente | URL | Formato | RFC | Acceso | ¿Usar? |
|---|---|---|---|---|---|
| **DENUE, sector 56** | https://www.inegi.org.mx/contenidos/masiva/denue/denue_00_56_csv.zip | ZIP 6.4 MB → CSV 32 MB (~59 mil filas), Latin-1 | No | Descarga directa | **Sí** |
| **DGSP federal** (seguridad privada autorizada) | https://dgsp.sspc.gob.mx/Regulacion_De_Empresas/Empresas_Autorizadas | HTML paginado por POST, 30 páginas (~1,500 empresas); ficha en `Detalle_Empresa?exp=NNN/AAAA` | No | Sin captcha; no hay descarga | **Sí** (raspado de 30 páginas) |
| DGSP sancionadas | https://dgsp.sspc.gob.mx/Regulacion_De_Empresas/Empresas_Sancionadas | HTML, 7 páginas | No | Sin captcha | Opcional |
| Padrón estatal de seguridad, Oaxaca | https://www.sspo.gob.mx/wp-content/uploads/2026/09/EMPRESAS-VIGENTES-AGOSTO-SEPTIEMBRE.pdf | PDF 0.4 MB | Variable | Directo | Opcional |
| Padrón estatal, Tamaulipas | https://www.tamaulipas.gob.mx/seguridadpublica/wp-content/uploads/sites/10/2026/08/empresas-de-seguridad-privada-autorizadas-julio-2026-1.pdf | PDF | Variable | Directo | Opcional |
| Padrón estatal, Quintana Roo | https://ssc.qroo.gob.mx/wp-content/uploads/2026/02/CATALOGO-TyS-emp-priv-CORTE-23-FEB-2026.pdf | PDF 0.3 MB | Variable | Directo | Opcional |
| Padrón estatal, Nuevo León | https://www.nl.gob.mx/sites/default/files/repositorio/Dependencias/Secretar%C3%ADa%20de%20Seguridad/Repositorios/20260721_padron_empresas_seguridad_julio.pdf | PDF | — | **No verificado** (403 a curl; abrir en navegador) | Opcional |
| SAT 69-B (operaciones simuladas) | http://omawww.sat.gob.mx/cifras_sat/Documents/Listado_Completo_69-B.csv | CSV 4.6 MB, cp1252 | **Sí** | Directo | **Sí**, tabla aparte `alertas_sat` |
| SAT No localizados | http://omawww.sat.gob.mx/cifras_sat/Documents/No%20localizados.csv | CSV 4.4 MB, cp1252 | **Sí** | Directo | **Sí**, tabla aparte |
| REPSE (STPS) | https://repse.stps.gob.mx/ | Consulta uno por uno | Sí | Sin descarga masiva | No (a lo mucho, una muestra manual) |
| SAT ValidaRFC | https://agsc.siat.sat.gob.mx/PTSC/ValidaRFC/index.jsf | Web | Sí | **Captcha** | No |

**Notas sobre el DENUE:**
- **SCIAN útiles:** 561610 y 561620 (seguridad y custodia); 561310, 561320 y 561330 (agencias de colocación, empleo temporal y suministro de personal).
- **Campos que traen:** `NOM_ESTAB`, `RAZ_SOCIAL`, `CODIGO_ACT`, `NOMBRE_ACT`, domicilio desglosado, `ENTIDAD`, `MUNICIPIO`, `TELEFONO`, `CORREOELEC`, `WWW`, `CLEE`. No trae RFC.
- **Licencia:** términos de libre uso del INEGI. Hay que citar "Fuente: INEGI, DENUE, \<fecha\>".

**Implicación:** ni el DENUE ni la DGSP traen RFC, así que la columna `rfc` quedará casi vacía. La verificación más fuerte será por **nombre + teléfono + correo**. Conviene agregar `correo`, `sitio_web` y `razon_social` a `empresas`.

---

## 2. Trampas reales (Medina): `anuncios/trampas_reales.jsonl`

**Resultado:** ~20 textos literales de 7 fuentes, pero **solo 4 son anuncios completos** (#1, #2, #6, #16). Los demás son frases cortas de TikTok. La mayoría de las notas describen las ofertas sin transcribirlas.

### Textos literales

| # | Texto | Fuente |
|---|---|---|
| 1 | "Aprovechen: últimas entradas ala mejor empresa: 4L3TRAS mujeres y hombres asta 9,000 semanales" | Quinto Elemento Lab/CLIP, 1-oct-2026, https://quintoelab.org/project/redes-sociales-telarana-enganchar-jovenes-promesas-empleo-mexico-algoritmo-reclutador |
| 2 | "Buena paga semanal. Hospedaje y comida. Vacaciones. Equipo táctico. Calzado y ropa" | Ídem; Grupo Animal, 20-mar-2026, https://grupoanimal.mx/verificacion-de-hechos/tiktok-reclutamiento-criminal-redes |
| 3 | "Grupo recluta: solo escribe, nosotros te recogemos" | Quinto Elemento Lab |
| 4 | "Anímate a ser parte de las filas de las 4 letras" | Quinto Elemento Lab |
| 5 | "Saca adelante a mamá (estamos reclutando)" | Quinto Elemento Lab |
| 6 | "Paga entre 8 mil a 10 mil semanal, el adiestramiento dura 2 meses con vivienda y armamento. Exmilitares o soldados ganan entre 10 mil y 15 mil semanal" | El Universal/CONNECTAS, 10-nov-2025, https://especiales.eluniversal.com.mx/2025/corredor-adiestramiento-del-narco/ |
| 7–11 | "Reclutamiento para las 4L" / "se está reclutando para las 4 letras, quién jala" / "ánimo razita, ando reclutando gente para las 4" / "urge gente de valor que quiera trabajar para las 4L" / "jálate a trabajar con la plebada de las 4 en Guadalajara, Jalisco, ánimo gente" | El Universal/CONNECTAS |
| 12–14 | "Las 4 letras estamos reclutando gente guerrera, únete al ruedo" / "La empresa de las 4 letras anda buscando gente que esté dispuesta a darlo todo" / "Únete a la nueva generación, si eres mayor de edad esta es tu oportunidad, ánimo plebada" | Infobae, 25-mar-2025, https://www.infobae.com/mexico/2025/03/25/cjng-en-tiktok-asi-son-los-videos-con-los-que-buscan-enganchar-a-jovenes-para-reclutarlos/ |
| 15 | "Las 4 letras anda reclutando, es tu oportunidad de cambiar tu vida" | Milenio, 10-nov-2025, https://www.milenio.com/policia/crimen-organizado-recluta-con-trabajos-falsos-videojuegos-y-citas |
| 16 | "¿Quieres salir adelante? La empresa 4NG está contratando. Muy buena paga, bióticos [sic], comida, hospedaje, ropa, entre más. No te quedes afuera." | El Imparcial, 27-mar-2025, https://www.elimparcial.com/mexico/2025/03/27/jovenes-suben-tiktoks-anunciando-que-se-uniran-al-cjng/ |
| 17 | "Hombres que quieran trabajar para la empresa (nombre del grupo criminal) se les pagará 8 mil por semana" | El Informador, 23-sep-2024, https://www.informador.mx/ideas/Asi-recluta-el-cartel-20240923-0002.html |
| 18 | Mensaje de un reclutador: "A ti te va a contactar la contadora, te van a mandar este tu boleto, nada más mándanos tu identificación." | Quadratín Edomex, 21-nov-2026, https://edomex.quadratin.com.mx/cae-joven-del-edomex-en-manos-del-cjng-con-falsa-oferta-de-trabajo/ |
| 19–21 | Publicaciones de TikTok cercanas al reclutamiento (no son anuncios) | Colmex, *Del scroll al "jale"* (ver §4) |

**Más textos posibles:** los PDFs del Colmex traen capturas de TikTok que se pueden pasar por OCR.

### Casos descritos sin texto (sirven de plantilla para variantes)

Cada caso trae puesto, sueldo, plataforma y lugar de cita:
- **Teuchitlán:** guardias, 4–12 mil, central de autobuses. Expansión, 24-mar-2025.
- **UnoTV, 17-mar-2025:** albañil, plomero o jornalero, hasta 5 mil semanales.
- **El Financiero, 16-feb-2025:** agencia falsa en Zapopan, 3 mil semanales más bono.
- **Infobae, 26-mar-2025:** SEGMEX, volantes de guardia o escolta, 3 mil semanales.
- **CONNECTAS:**
  - 4 mil semanales y cita en la Nueva Central Camionera.
  - Cortador de agave.
- **Quinto Elemento:**
  - Grupos de Facebook "Bolsa de Trabajo GDL" que derivan a WhatsApp.
  - "Entrenamiento" en Tala.
- **UnoTV, 16-abr-2026:** Zapopan, 20 mil semanales.
- **N+, 4-feb-2026:** SMS con lada de Nogales, 5 mil diarios y enlace a WhatsApp.
- **Oaxaca → Jalisco** (Infobae y Proceso, sep-2026): guardia sin experiencia, 4 mil semanales.
- **Edomex** (Proceso, 28-jun-2025): operador de tráiler, 5 mil semanales.
- **Chihuahua** (UnoTV, 6-ago-2025): corte de sandía, por SMS.
- **Michoacán** (Infobae, 16-jun-2026): corte de limón.
- **Querétaro:** N+ (20-ago-2025) y Publimetro (26-may-2026).
- **Sonora:** UnoTV, 7-feb-2024.
- **Nayarit:** Meganoticias, 22-oct-2026, esquema 2x2.

**Discrepancia por resolver:** en Teuchitlán, unas fuentes dicen 4–12 mil "semanales" (Expansión, Milenio) y otras "mensuales" (Infobae, Colmex).

**No verificados:**
- El Heraldo (403).
- CNN Español (451).
- El Sol de Durango (403).

---

## 3. Catálogo de señales (Medina): `senales.csv`

Son 30 señales con fuente, en las 5 categorías del esquema.

### Contacto
| # | Señal | Fuente |
|---|---|---|
| 1 | Paso de un post público a DM, WhatsApp o Telegram | Quinto Elemento; Grupo Animal; Infobae, 7-oct-2026 |
| 2 | "Solo escribe", sin datos de la empresa | Colmex 2025; Quinto Elemento |
| 3 | SMS no solicitado con enlace a WhatsApp y lada foránea | N+, 4-feb-2026 |
| 4 | Contacto sin haberse postulado | N+, https://www.nmas.com.mx/nacional/seguridad/como-saber-si-hay-vacantes-trabajo-falsas-asi-identificas-no-caer-crimen-organizado/ |
| 5 | Vacante solo en Facebook, WhatsApp o TikTok | N+ |
| 6 | Números de otras ciudades o cambios de número | ITESO, https://cruce.iteso.mx/identifica-ofertas-laborales-falsas/ |
| 7 | Piden INE o datos sensibles antes de la entrevista | Gobierno de Jalisco, vía El Imparcial, 18-mar-2026; SSP Puebla |
| 8 | Secreto, "no avises a tu familia" | Fiscalía de Sonora; N+ |
| 9 | Presión, "oportunidad única" | Gobierno de Jalisco; UnoTV |

### Empresa
| # | Señal | Fuente |
|---|---|---|
| 10 | Empresa no verificable (sin RFC, domicilio, web ni correo institucional) | STPS, vía UnoTV, 14-dic-2025; SSC CDMX |
| 11 | "La empresa" como eufemismo: 4 letras, 4L, 4NG | Colmex 2025; Infobae; El Imparcial |
| 12 | Fachada de seguridad privada o agencia falsa | Infobae, 26-mar-2025; El Financiero |
| 13 | Plantillas genéricas, logos sin permiso | ITESO; Fiscalía de Chihuahua |

### Oferta
| # | Señal | Fuente |
|---|---|---|
| 14 | Sueldo desproporcionado | SSPC; STPS; Gobierno de Jalisco |
| 15 | "Sin experiencia", "contratación inmediata" | Milenio; ITESO; Grupo Animal |
| 16 | Paquete de pago, hospedaje y entrenamiento (en el estudio aparecen juntos, correlación de 0.7 a 0.82) | Colmex 2025, sección III.B |
| 17 | Equipo táctico, armamento, adiestramiento; pagan más a exmilitares | Quinto Elemento; CONNECTAS |
| 18 | Puestos gancho: guardia, chofer, albañil, jornalero, cortador, trailero | SSPC; UnoTV; CONNECTAS |
| 19 | Dirigida a "madres solteras" o "saca adelante a mamá" | Colmex 2025; N+ |
| 20 | Vacaciones pagadas, 2x2, ropa y calzado | Meganoticias; Quinto Elemento |
| 21 | Cobro por adelantado (más típico de **fraude** que de reclutamiento) | SSC CDMX; SSPE Chihuahua |

### Lugar
| # | Señal | Fuente |
|---|---|---|
| 22 | Trabajo en otro estado con boleto o viáticos pagados | SSP Puebla; STPS |
| 23 | Cita en central de autobuses | SSPC; Infobae; Quadratín |
| 24 | "Nosotros te recogemos", Uber o Didi pagado | Quinto Elemento; ITESO |
| 25 | Entrevista en casa particular o domicilio distinto al anunciado | Gobierno de Jalisco; SSP Puebla |
| 26 | Destinos recurrentes: Puerto Vallarta, Tala, Teuchitlán, Zacatecas, Apatzingán | Proceso; El Financiero; CONNECTAS |

### Lenguaje
| # | Señal | Fuente |
|---|---|---|
| 27 | Emojis: 🐓 🆖 🥷 🪖 👿 👹 🧿 🍕 | Colmex 2025, Tabla 1 |
| 28 | Hashtags: #4letras #4l #ng #mencho #trabajoparalamaña #maña #belicones… | Colmex 2025, Tabla 2 |
| 29 | Jerga: jale, la maña, plebada, razita, quién jala, gente de valor | Colmex 2025 y 2026; CONNECTAS |
| 30 | Ofuscación: "4L3TRAS", faltas de ortografía; narcocorridos | Grupo Animal; Quinto Elemento; Colmex |

No se encontraron listas propias de la CNDH, el Senado, UNODC, Reinserta ni Causa en Común, ni una alerta formal de la Fiscalía de Jalisco.

---

## 4. Documentos para RAG (Medina): `rag/`

| Documento | URL | Formato |
|---|---|---|
| **Colmex y Northeastern, *Nuevas fronteras en el reclutamiento digital: estrategias del crimen organizado en TikTok*** (abr-2025, 100 cuentas) | https://violenciaypaz.colmex.mx/archivos/UHVibGljYWNpb24KIDExNQpkb2N1bWVudG8=/SVyP%20-%20TikTok%20reclutamiento%20-%20abril%202024.pdf | PDF, 24 pp. |
| Boletín de prensa de ese estudio | https://violenciaypaz.colmex.mx/archivos/UHVibGljYWNpb24KIDExNgpkb2N1bWVudG8=/Boletin%20de%20Prensa%20-%20TikTok%20abril%202025.pdf | PDF |
| Colmex, *Del scroll al "jale"* (2026) | https://violenciaypaz.colmex.mx/archivos/UHVibGljYWNpb24KIDE0MApkb2N1bWVudG8=/ScrollAlJale.pdf | PDF, 96 pp., 14.5 MB |
| Colmex, "A un año del Rancho Izaguirre: algoritmos y reclutamiento" (mar-2026) | https://violenciaypaz.colmex.mx/archivos/UHVibGljYWNpb24KIDEyNgpkb2N1bWVudG8=/Al%20momento%20algoritmos%20y%20reclutamiento%20-%20Difusi%C3%B3n.pdf | PDF, 9 pp. |
| REDIM, reclutamiento de NNA (2023) | https://investigaciones.derechosinfancia.org.mx/wp-content/uploads/2023/03/Reportaje-reclutamiento-ilicito-otra-fuente_compressed-1-1.pdf | PDF, 33 pp. |
| Quinto Elemento Lab/CLIP, *El Algoritmo Reclutador* | (URL de §2) | HTML |
| El Universal/CONNECTAS, "Corredor de adiestramiento del narco" | (URL de §2) | HTML |
| InSight Crime, reclutamiento forzado del CJNG (25-mar-2025) | https://insightcrime.org/es/news/campo-exterminio-mexico-expone-horrores-reclutamiento-forzado-cjng/ | HTML |
| Milenio, "Videojuegos, trabajos falsos y citas en terminales" (10-nov-2025) | (URL de §2) | HTML |
| Ficha gob.mx sobre actividades de NNA reclutados | https://www.gob.mx/cms/uploads/attachment/file/642477/ACTIVIDADES.pdf | PDF, 1 p. |
| SSPE Chihuahua, alerta de fraude por SMS (contraejemplo: fraude, no reclutamiento) | https://chihuahua.gob.mx/sites/default/atach2/noticias/adjuntos/2025-06/Alerta%20Polic%C3%ADa%20Cibern%C3%A9tica%20de%20la%20SSPE%20sobre%20nueva%20modalidad%20de%20fraude%20en%20redes%20sociales.pdf | PDF |
| UNODC, *Global Report on Trafficking in Persons 2024* (en inglés, contexto general) | https://www.unodc.org/documents/data-and-analysis/glotip/2024/GLOTIP2024_BOOK.pdf | PDF, 18 MB |

No se encontraron como PDF: el informe de la SEGOB sobre reclutamiento de NNA, el estudio de Reinserta ni un dictamen del Senado.

---

## 5. Ofertas legítimas (Adolfo): `anuncios/legitimos.jsonl`

**Cambio respecto a la propuesta:** el Periódico de Ofertas de **Oaxaca ya no está disponible**. Los PDFs antiguos dan 404 y su visor en el SNE también. Hay que usar CDMX y otros estados.

**Limitación importante:** los periódicos solo traen una **fila de tabla** por vacante (ID, puesto, empresa, sueldo, experiencia), no el texto del anuncio. El texto completo está en la ficha del Portal del Empleo con el mismo ID, y hay que copiarlo a mano. Además, una fila de tabla no se parece a un post de Facebook. Eso refuerza la necesidad de que el generador reescriba los legítimos en registro coloquial, para que el modelo no aprenda "formal = legítimo".

| Fuente | URL | Formato | Volumen | ¿Usar? |
|---|---|---|---|---|
| **Periódico de Ofertas CDMX** (PDF) | https://trabajo.cdmx.gob.mx/servicios/servicio/ofertas-de-empleo-cdmx; ej. https://trabajo.cdmx.gob.mx/storage/app/media/POE_2A_NOVIEMBRE_2026.pdf | PDF 4.6 MB con texto seleccionable. Hay números de 1A_NOV, 2A_OCT, 1A/2A_JUL y 2A_JUN de 2026 | ~450 vacantes por número | **Sí**, fuente principal |
| Visores del SNE por estado | `https://publicaciones.empleo.gob.mx/periodicos/<estado>/index.html`; texto en `.../files/basic-html/pageN.html` | HTML por página | ~20 páginas × 9–10 vacantes | Sí, para diversidad regional. Funcionan: Puebla, Yucatán, Coahuila, Tamaulipas, Zacatecas, Edomex, Hidalgo, SLP, Nayarit, Colima, Campeche, Guerrero |
| Portal del Empleo, fichas por ID | empleo.gob.mx (app; ruta `puesto-de-trabajo/vacante/...`) | Web | A mano, 60–100 fichas | Sí, para el texto completo. Términos: uso personal y no comercial, citando URL y fecha de consulta |

**Ejemplos de vacantes extraídas (CDMX):**
- `20979750 GUARDIA RECEPCIONISTA Grupo IPS 11,500 6 meses-1 año`
- `20048409 CUSTODIO EN UNIDADES BLINDADAS Sistema Cobra de Seguridad Privada en Carretera 13,000`

### Negativos difíciles

| Tipo | Fuente | URL | Estado |
|---|---|---|---|
| Jornaleros en EUA vía SNE (35 mil al mes, transporte) | ADN40, 13-ene-2026 | https://www.adn40.mx/internacional/2026-01-13/abren-vacantes-para-trabajo-agricola-en-estados-unidos-sueldo-35-mil-pesos/ | Verificado |
| Jornaleros de tomate en Jalisco, reclutados en Tabasco, con **transporte y hospedaje gratis** | ADN40, 17-jul-2026 | https://www.adn40.mx/mexico/2026-07-17/buscan-trabajadores-en-este-municipio-de-jalisco-y-ofrecen-transporte-hospedaje-y-prestaciones-asi-puedes-postularte/ | Verificado; **caso ideal** |
| Jornaleros en Navolato, Sinaloa (transporte y comedor) | Tus Buenas Noticias | https://tusbuenasnoticias.com/sinaloa/no-tienes-trabajo-aqui-te-compartimos-algunas-vacantes/ | Verificado (2021, actualizado 2024) |
| Movilidad laboral SNE (Canadá ~36 mil, choferes, fresas) | viveusa.mx, TV Azteca, El Imparcial, Milenio | — | No verificados; 30–60 notas fáciles de encontrar |
| Trabajo en el extranjero vía SNE | https://www.empleo.gob.mx/movilidad-laboral · https://www.empleo.gob.mx/trabaja-en-el-extranjero | Web | Verificado; fichas a mano |
| PTAT México–Canadá | https://seecat.qroo.gob.mx/wp-content/uploads/2025/04/3.-PTAT-actualizado-2025.pdf | PDF, 2 pp. | Existe; no publica anuncios individuales |
| Seguridad privada registrada | Vacantes del periódico de CDMX (Grupo IPS, Sistema Cobra, SEPSA, Autoritas) cotejadas con el padrón | — | Sí |

**Padrón federal de seguridad privada en PDF** (sirve en lugar de raspar la DGSP, aunque es de nov-2023): https://www.gob.mx/cms/uploads/attachment/file/872579/listado-empresas-seguridad-autorizados-vigentes-nov23-24112023r.pdf

**Indeed, OCC, Computrabajo:** sus términos prohíben la extracción automática. Si se usan, que sea a mano y pocas.

**Esfuerzo estimado para ~300 legítimos (≥30 difíciles):** 15–20 horas-persona.

**Términos de uso del Portal del Empleo:** prohíben ofertas que pidan invertir dinero, multinivel, contratar menores, empresas "con nombre irreal o genérico" y datos de contacto inconsistentes. Sirven como fuente oficial para el catálogo de señales.
