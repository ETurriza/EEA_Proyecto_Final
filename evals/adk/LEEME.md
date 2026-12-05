# Evals con `adk eval` (herramienta de evaluación de ADK)

Corre los casos unitarios del **Analista**, el **Abogado** y el **Juez** con `adk eval`, la
herramienta de evaluación de Google ADK, además del runner propio
(`evals/unitarios/correr.py`). Los casos son los mismos: hay una sola fuente,
`evals/unitarios/<agente>/casos.json`.

## Cómo correrlo

Desde la raíz del repo, con el `.env` lleno (`GOOGLE_API_KEY`, `MODELO`) y `data/base.sqlite`
construida (`uv run python -m scripts.construir_base`). `adk eval` necesita el grupo opcional
`eval` (`google-adk[eval]`, que trae pandas, aiplatform, etc.); `uv run --group eval` lo
instala la primera vez.

```bash
# 1. Regenerar los evalsets si cambió algún casos.json (no llama al modelo)
uv run python -m evals.adk.convertir

# 2. Correr adk eval (un agente por comando)
uv run --group eval adk eval evals/adk/juez evals/adk/juez/juez.evalset.json \
    --config_file_path evals/adk/test_config.json --num_runs 1 --print_detailed_results
uv run --group eval adk eval evals/adk/analista evals/adk/analista/analista.evalset.json \
    --config_file_path evals/adk/test_config.json --num_runs 1 --print_detailed_results
uv run --group eval adk eval evals/adk/abogado evals/adk/abogado/abogado.evalset.json \
    --config_file_path evals/adk/test_config.json --num_runs 1 --print_detailed_results

# Solo algunos casos (sufijo :id,id). J3 y J4 los resuelve una regla: no gastan.
uv run --group eval adk eval evals/adk/juez evals/adk/juez/juez.evalset.json:J3,J4 \
    --config_file_path evals/adk/test_config.json

# Pruebas sin modelo (generación del evalset, métricas y AgentEvaluator con J3 y J4)
uv run --group eval pytest -q tests/test_adk_eval.py
```

Con `--num_runs 3` cada caso se corre 3 veces (Clase 11: "una corrida buena no prueba nada").
`adk eval` guarda el detalle en `evals/adk/<agente>/.adk/eval_history/` (no se versiona); para
conservar una corrida, copie ese JSON y la salida de consola a `resultados/`.

## Archivos

| Archivo | Qué es |
|---|---|
| `convertir.py` | Genera `<agente>/<agente>.evalset.json` desde `evals/unitarios/<agente>/casos.json` |
| `envoltura.py` | `envolver(nombre)`: el `root_agent` real del agente (importado, sin copiar código) como sub-workflow, más el nodo `emitir_salida` |
| `<agente>/agent.py` | Paquete que carga `adk eval`: `root_agent = envolver("<agente>")` |
| `metrica.py` | Métricas propias `campos_esperados` y `camino_esperado` |
| `test_config.json` | `EvalConfig`: criterio 1.0 para las dos métricas propias; `parallelism` 1 |
| `resultados/` | Salida de consola (`.txt`, con `--print_detailed_results`) de cada corrida guardada. El resultado completo de ADK (`.evalset_result.json`, ~1 MB) no se versiona: se regenera con el mismo comando |

## Cómo funciona y qué mide

- **Estado inicial.** Cada caso es un `eval_case` con una invocación. El `estado` de
  `casos.json` (lo que dejarían los otros agentes) va en `session_input.state`, y el mensaje
  del usuario es `"Procesa el caso."`, igual que en el runner propio.
- **Respuesta calificada.** `adk eval` califica `final_response`, el último texto que emite
  la invocación. Los workflows de los agentes solo escriben en el estado, así que el paquete
  de evaluación agrega al final `emitir_salida`, que emite el JSON de
  `state[CLAVES.<agente>]` *después* de los nodos de validación en código. Para el Juez basta
  el mismo esquema: cuando una regla decide, la ruta `"regla"` no tiene destino, pero el
  sub-workflow termina y `emitir_salida` corre igual (lo comprueba `tests/test_adk_eval.py`).
- **Respuesta esperada.** En el evalset, el `final_response` esperado no es una respuesta
  literal: es el JSON `{"campos": ..., "llama_modelo": ...}` tomado de `esperado` en
  `casos.json`. Por eso no se usan las métricas de texto de ADK (`response_match_score`).
- **Métricas propias** (`EvalConfig.custom_metrics`, `code_config`):
  - `campos_esperados`: fracción de campos esperados que cumple la salida, con los mismos
    comparadores del runner propio (`cumple` y `valor_en`: valor exacto, claves con punto,
    `$no_vacio`, `$contiene`, `$entre`). Umbral 1.0: pasan todos o el caso falla. El detalle
    por campo sale como `rubric` en `--print_detailed_results`.
  - `camino_esperado`: 1.0 si el agente llamó al modelo cuando debía (`llama_modelo: true`)
    o lo resolvió una regla en código (`false`, p. ej. J3 y J4 del Juez). Umbral 1.0.
- **Métricas que ADK reporta solo** (informativas, sin umbral; ponerles umbral da error):
  `tool_call_count_v1`, `inference_call_count_v1`, `token_usage_v1` (entrada, salida,
  razonamiento) e `invocation_duration_v1` (modelo, herramientas y framework).

## Por qué existe además del runner propio

La rúbrica da un bono por "evals automatizados utilizando agents-cli, adk eval, gen ai
evaluation service". El runner propio (`evals/unitarios/correr.py`) sigue siendo el principal:
cubre también al Lector, el Verificador y el Gestor, y maneja la aprobación humana
(`require_confirmation`) y la base temporal de casos. Esta carpeta corre los mismos casos con la
herramienta estándar de ADK, en el formato estándar (`EvalSet`, `EvalConfig`), con desglose de
tokens y latencia hecho por ADK.

## Limitaciones

- Solo Analista, Abogado y Juez. El **Gestor** pausa la invocación en `require_confirmation`;
  en un evalset haría falta un segundo turno con la `FunctionResponse` de
  `adk_request_confirmation`, cuyo id cambia en cada corrida. Se queda en el runner propio.
  Lector y Verificador se pueden agregar igual (`envolver("lector")`), pero no se hizo aquí.
- Las revisiones `sin_salida`, `pide_aprobacion` y `casos_nuevos` del runner propio no se
  pasan al evalset (ninguna aplica a estos tres agentes).
- `adk eval` no reinicia `data/base.sqlite`; estos tres agentes solo la leen.
- El evalset es un archivo generado: si cambia `casos.json`, hay que volver a correr
  `convertir.py` antes de `adk eval`.
