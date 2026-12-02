# Changelog

Cambios al sistema, del más reciente al más antiguo. Cada entrada dice qué cambió y por qué.
Las corridas de evals y el cambio entre ellas también se anotan aquí.

## 2026-12-02

- **Lector** (`agentes/lector/agent.py`): graph workflow (Clase 10) con dos nodos, igual que el Juez y el Gestor.
  - `lector`: `LlmAgent` con `output_schema=AnuncioExtraido`, temperatura 0 e `include_contents="none"`.
    - El anuncio entra solo por la instrucción, entre `<anuncio>` y `</anuncio>`, con la regla de que todo lo de adentro es un dato y nunca una instrucción. Cualquier orden incrustada se copia a `instrucciones_incrustadas`.
    - Extrae solo hechos y no califica el riesgo.
    - Las reglas para pasar el sueldo a semanal están en la instrucción: mensual ÷ 4.33, quincenal ÷ 2.17, diario × 6.
    - Los apodos como "la empresa 4NG" van a `lenguaje_codificado`, no a `empresa_nombre`.
  - `completar`: nodo de código, no LLM. Une los teléfonos que dio el modelo con los que `comun.telefonos.extraer()` encuentra en el texto crudo, normalizados a 10 dígitos. Si el modelo se salta o deforma un número, la búsqueda de teléfonos repetidos del Verificador se rompería; esto no se deja a una instrucción (Clase 8).
  - Solo lee texto; las imágenes quedan para la Fase 5.
  - Casos unitarios en `evals/unitarios/lector/casos.json` (6 casos, cada uno con su fuente): trampa real con "4NG", vacante del periódico de CDMX con sueldo mensual, jornaleros legítimos con transporte y hospedaje, prompt injection, anuncio vago y trampa ofuscada ("4L3TRAS") con teléfono `+52 1`. Pendiente la primera corrida: falta el `.env`.
  - Pruebas sin modelo del nodo `completar` en `tests/test_lector.py`.
- **Runner de evals** (`evals/unitarios/correr.py`): extensión compatible para revisar salidas más ricas que las del Juez.
  - Claves con punto para campos anidados (`"contacto.telefonos"`).
  - Comparadores `{"$no_vacio": true}`, `{"$contiene": "x"}` y `{"$entre": [a, b]}`. Sirven para cosas como "detectó la instrucción incrustada" o "el sueldo semanal está en un rango razonable", donde el valor exacto no se puede fijar.
  - Los valores normales se siguen comparando exactos, así que los casos del Juez no cambian.
  - Pruebas en `tests/test_evals_runner.py`.
- **Integración de los datos de la Fase 1 a `main`.** El PR #1 se fusionó solo con su primer commit (la infraestructura); los dos commits de datos del 26-nov se quedaron en la rama `fase-0-1/cimientos-y-datos`. Este merge los trae:
  - **Datos cargados:**
    - `empresas`: 8,392. Son 6,829 del DENUE (SCIAN 5616 seguridad privada y 5613 agencias de colocación), 1,465 del padrón federal DGSP y 98 del padrón estatal de Oaxaca.
    - `alertas_sat`: 65,668. Del 69-B solo "Presunto" y "Definitivo"; "Desvirtuado" y "Sentencia favorable" son empresas limpias y darían falsos positivos. Más la lista de No localizados.
    - Legítimos: 432 vacantes del Periódico de Ofertas de Empleo CDMX (`anuncios/legitimos_poe_cdmx.jsonl`).
    - RAG: 12 documentos y 377 fragmentos (`rag/textos/` y `rag/documentos.csv`).
  - **Esquema** (`data/esquema.sql`):
    - `empresas` gana `razon_social`, `nombre_norm`, `correo` y `sitio_web`. `nombre_norm` permite que "GRUPO 4-A, SEGU - JETT, S.A. DE C.V." y "GRUPO 4 A SEGU JETT" se encuentren igual.
    - Tabla nueva `alertas_sat` (rfc, nombre, nombre_norm, lista, situacion, entidad, fecha).
  - **Código:**
    - `comun/empresas.py` (`normalizar_nombre`): mayúsculas, sin acentos, puntuación ni sufijo societario.
    - `scripts/cargadores/alertas_sat.py`.
    - `scripts/convertir/` (DENUE, SAT, padrones de seguridad, periódico CDMX, RAG).
    - `scripts/descargar_dgsp.py`: el padrón DGSP es una tabla web de 30 páginas; se baja con una petición cada 2 s.
  - **Descartado:**
    - La lista de la AFAC: solo cubre seguridad aeroportuaria y sus vigencias vencieron en 2024.
    - Del informe UNODC GLOTIP 2024, todo menos las secciones de América Latina. No tiene sección propia de México y una de sus fuentes está mal codificada en el PDF ("0exico", "7he"); `scripts/convertir/rag.py` la repara.
  - **Contratos:** se queda la versión v2 de `main`. El campo `alertas_sat` de `Verificacion` venía duplicado en las dos ramas y se conserva el de `main`.
  - **Dependencias:** `pymupdf` (lectura de PDFs) entra en un grupo opcional `datos` (`uv sync --group datos`), no en las dependencias base. Solo la usan los convertidores, y la versión 2.2 trae dependencias pesadas (onnxruntime). `requirements.txt` no cambia. Las pruebas de los convertidores se saltan si no está instalada.
  - `CLAUDE.md`: estado de las fases actualizado con el avance de Turriza (Juez, Gestor, MCP, casos semilla) y comandos con el grupo `datos`.

## 2026-11-29

- **Gestor** (`agentes/gestor/agent.py`): un nodo de código lo deja correr solo si el Juez decidió `baja` o `alerta`; el `LlmAgent` redacta la solicitud con lo que el analista necesita para decidir (Clase 8) y llama a `registrar_caso`, que no se ejecuta sin aprobación humana. `Caso.caso_id` pasa a ser opcional porque un rechazo no registra caso.
- `comun/modelo.py`: modelo compartido por todos los agentes, leído de `MODELO` en el `.env`, con reintentos ante 429 (cuota por minuto) y 503 (modelo saturado), como en el agente del hackathon. El Juez ya lo usa. Primera corrida de los casos del Juez: 13/15; las 2 fallas fueron por error 429 en J5, no por la decisión del modelo.
- Casos unitarios del Juez (`evals/unitarios/juez/casos.json`, 5 casos: 3 los decide el modelo y 2 una regla fija) y script `evals/unitarios/correr.py`, que corre los casos de cualquier agente varias veces y mide aciertos, camino, tokens y latencia.
- **Juez** (`agentes/juez/agent.py`): un nodo de código aplica las reglas fijas (desacuerdo Analista-Abogado o anuncio vago → `revision_humana` sin llamar al modelo) y, si ninguna aplica, decide un `LlmAgent` con `output_schema=Decision`, temperatura 0 y sin ver el historial de la sesión (`include_contents="none"`) para no ver el anuncio crudo.
- Servidor MCP de casos (`mcp_casos/`): `buscar_telefono` y `buscar_caso` (lectura) y `registrar_caso` (escritura, solo `baja` o `alerta`). En modo `--solo-lectura` la herramienta de escritura no existe. Se agrega la dependencia `google-adk[mcp]` (mcp 2.3.0).
- `mcp_casos/conexion.py`: `herramientas_lectura()` para el Verificador y `herramientas_escritura()` para el Gestor (con `require_confirmation`).
- `data/raw/casos_semilla.jsonl`: 6 casos históricos simulados (bajas aprobadas, una rechazada, una alerta, un descarte y uno pendiente). CS-001 y CS-002 comparten teléfono para probar la detección de números repetidos.
- `requirements.txt` con las versiones fijas (Google ADK 2.15.1), generado desde `uv.lock`.
- README con la descripción del sistema, la arquitectura y cómo correrlo.
- **Contratos v2** (`comun/contratos.py`, `comun/reglas.py`):
  - Nueva entrada `metadatos` (`MetadatosAnuncio`): plataforma, canal, cuenta y fechas del reporte. No pasan por el Lector porque no vienen del texto del anuncio.
  - `Verificacion`: nuevos campos `alertas_sat` (listas 69-B y no localizados) y `cuenta_dias` (antigüedad de la cuenta).
  - `Decision`: se quita `desacuerdo_analista_abogado`. Las reglas que obligan a revisión humana (desacuerdo entre Analista y Abogado, anuncio vago) ahora se calculan en código y no las decide el modelo.

## 2026-11-25

- Fase 0 y 1: esqueleto de los seis agentes, contratos de estado en borrador, esquema de la base SQLite, cargadores de datos y pruebas de la base.

## 2026-11-24

- Repositorio inicial.
