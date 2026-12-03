# Changelog

Cambios al sistema, del más reciente al más antiguo. Cada entrada dice qué cambió y por qué.
Las corridas de evals y el cambio entre ellas también se anotan aquí.

## 2026-12-01

- Casos unitarios del Gestor (`evals/unitarios/gestor/casos.json`): baja aprobada, baja rechazada, alerta aprobada y un descarte en el que no debe correr. `evals/unitarios/correr.py` ahora hace de analista (aprueba o rechaza), usa una base temporal con los casos semilla y comprueba que no haya casos nuevos antes de aprobar ni después de un rechazo.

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
