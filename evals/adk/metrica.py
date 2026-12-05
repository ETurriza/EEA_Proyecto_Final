"""Métricas propias para `adk eval` (EvalConfig.custom_metrics, code_config).

Comparan la salida del agente con lo esperado en evals/unitarios/<agente>/casos.json con los
MISMOS comparadores del runner propio (`cumple` y `valor_en` de evals/unitarios/correr.py):
valor exacto, claves con punto, $no_vacio, $contiene y $entre.

Cómo llegan los datos (los arma evals/adk/convertir.py):
- actual:   `final_response` de la invocación = JSON de state[CLAVES.<agente>], que emite
            el nodo `emitir_salida` (evals/adk/envoltura.py).
- esperado: `final_response` esperado = JSON {"campos": {...}, "llama_modelo": bool}, es decir,
            la parte de `esperado` de casos.json que se puede revisar desde una invocación.
            No es la respuesta literal: es la especificación de lo que debe cumplir.

Cada función recibe (eval_metric, actual_invocations, expected_invocations,
conversation_scenario) y devuelve un EvaluationResult con `per_invocation_results`
(ADK lo exige). El detalle de cada campo va en `rubric_scores` (rubric_id = campo).
"""

import json

from google.adk.evaluation.eval_metrics import EvalStatus
from google.adk.evaluation.eval_rubrics import RubricScore
from google.adk.evaluation.evaluator import EvaluationResult, PerInvocationResult

from evals.unitarios.correr import cumple, valor_en


def _texto(contenido) -> str:
    partes = contenido.parts if contenido and contenido.parts else []
    return "".join(p.text or "" for p in partes)


def _json(contenido):
    """El JSON del texto de un Content, o None si no hay texto o no es JSON."""
    try:
        return json.loads(_texto(contenido))
    except (json.JSONDecodeError, TypeError):
        return None


def llamadas_modelo(invocacion) -> int:
    """Llamadas al modelo de una invocación: eventos con usage_metadata o model_version."""
    datos = invocacion.intermediate_data
    eventos = getattr(datos, "invocation_events", None) or []
    return sum(1 for e in eventos if e.usage_metadata is not None or e.model_version)


def revisar_campos(salida, campos: dict) -> list[RubricScore]:
    """Una calificación por campo esperado (1.0 si cumple, 0.0 si no)."""
    revisiones = []
    for clave, esperado in campos.items():
        valor = valor_en(salida, clave) if isinstance(salida, dict) else None
        ok = cumple(valor, esperado)
        revisiones.append(RubricScore(
            rubric_id=clave,
            score=float(ok),
            rationale=(f"esperado {json.dumps(esperado, ensure_ascii=False)}; "
                       f"obtenido {json.dumps(valor, ensure_ascii=False)[:200]}"),
        ))
    return revisiones


def _resultado(por_invocacion: list[PerInvocationResult]) -> EvaluationResult:
    calificadas = [r for r in por_invocacion if r.score is not None]
    if not calificadas:
        return EvaluationResult(per_invocation_results=por_invocacion)
    promedio = sum(r.score for r in calificadas) / len(calificadas)
    return EvaluationResult(
        overall_score=promedio,
        overall_eval_status=EvalStatus.PASSED if promedio == 1.0 else EvalStatus.FAILED,
        per_invocation_results=por_invocacion,
    )


def _pares(actual, esperado):
    return zip(actual, esperado or [None] * len(actual))


def campos_esperados(eval_metric, actual_invocations, expected_invocations=None,
                     conversation_scenario=None) -> EvaluationResult:
    """Fracción de campos esperados que cumple la salida (1.0 = todos)."""
    resultados = []
    for actual, esperado in _pares(actual_invocations, expected_invocations):
        spec = _json(esperado.final_response) if esperado else None
        campos = (spec or {}).get("campos")
        if not campos:
            resultados.append(PerInvocationResult(actual_invocation=actual,
                                                  expected_invocation=esperado))
            continue
        revisiones = revisar_campos(_json(actual.final_response), campos)
        score = sum(r.score for r in revisiones) / len(revisiones)
        resultados.append(PerInvocationResult(
            actual_invocation=actual,
            expected_invocation=esperado,
            score=score,
            eval_status=EvalStatus.PASSED if score == 1.0 else EvalStatus.FAILED,
            rubric_scores=revisiones,
        ))
    return _resultado(resultados)


def camino_esperado(eval_metric, actual_invocations, expected_invocations=None,
                    conversation_scenario=None) -> EvaluationResult:
    """1.0 si el agente tomó el camino esperado: llamó al modelo o lo resolvió una regla en
    código (`llama_modelo` de casos.json). Sin `llama_modelo`, no se evalúa."""
    resultados = []
    for actual, esperado in _pares(actual_invocations, expected_invocations):
        spec = _json(esperado.final_response) if esperado else None
        if not spec or "llama_modelo" not in spec:
            resultados.append(PerInvocationResult(actual_invocation=actual,
                                                  expected_invocation=esperado))
            continue
        n = llamadas_modelo(actual)
        ok = spec["llama_modelo"] == (n > 0)
        resultados.append(PerInvocationResult(
            actual_invocation=actual,
            expected_invocation=esperado,
            score=float(ok),
            eval_status=EvalStatus.PASSED if ok else EvalStatus.FAILED,
            rubric_scores=[RubricScore(
                rubric_id="llama_modelo", score=float(ok),
                rationale=f"esperado {spec['llama_modelo']}; llamadas al modelo: {n}",
            )],
        ))
    return _resultado(resultados)
