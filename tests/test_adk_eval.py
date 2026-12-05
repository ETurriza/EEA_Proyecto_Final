"""Pruebas de evals/adk (adk eval) sin llamar al modelo.

Usan el grupo opcional `eval` (google-adk[eval]); sin él se saltan:
    uv run --group eval pytest tests/test_adk_eval.py
"""

import asyncio
import json
import os

import pytest

os.environ.setdefault("MODELO", "modelo-de-prueba")  # comun.modelo lo lee al construir

try:
    # Dependencias que solo trae el extra [eval]: sin ellas AgentEvaluator importa, pero
    # falla al correr con "Eval module is not installed".
    import pandas  # noqa: F401
    import tabulate  # noqa: F401
    from google.adk.evaluation.agent_evaluator import AgentEvaluator
    from google.adk.evaluation.eval_case import Invocation, InvocationEvent, InvocationEvents
    from google.adk.evaluation.eval_config import EvalConfig
    from google.adk.evaluation.eval_metrics import EvalStatus
    from google.adk.evaluation.eval_set import EvalSet
except ModuleNotFoundError:
    pytest.skip("adk eval usa el grupo opcional: uv sync --group eval", allow_module_level=True)

from google.genai import types

from evals.adk import convertir, metrica
from evals.adk.convertir import CARPETA

ESTADO_REGLA = ("J3", "J4")  # casos del Juez que resuelve una regla en código, sin LLM


def _contenido(texto: str) -> types.Content:
    return types.Content(role="model", parts=[types.Part(text=texto)])


def _invocacion(texto: str, llamadas: int = 0) -> Invocation:
    eventos = [InvocationEvent(author="juez", model_version="gemini-x") for _ in range(llamadas)]
    return Invocation(
        user_content=types.Content(role="user", parts=[types.Part(text="Procesa el caso.")]),
        final_response=_contenido(texto),
        intermediate_data=InvocationEvents(invocation_events=eventos),
    )


@pytest.mark.parametrize("nombre", convertir.AGENTES)
def test_evalset_se_genera_y_valida(tmp_path, nombre):
    archivo = convertir.convertir(nombre, destino=tmp_path)
    es = EvalSet.model_validate_json(archivo.read_text(encoding="utf-8"))
    casos = json.loads((convertir.UNITARIOS / nombre / "casos.json").read_text(encoding="utf-8"))
    assert [c.eval_id for c in es.eval_cases] == [c["id"] for c in casos]
    for ec, caso in zip(es.eval_cases, casos):
        assert ec.session_input.app_name == nombre
        assert ec.session_input.state == caso["estado"]
        spec = json.loads(ec.conversation[0].final_response.parts[0].text)
        assert spec["campos"] == caso["esperado"]["campos"]


def test_config_valida():
    cfg = EvalConfig.model_validate_json((CARPETA / "test_config.json").read_text())
    assert set(cfg.criteria) == {"campos_esperados", "camino_esperado"}


def test_metrica_campos_con_comparadores():
    esperado = _invocacion(json.dumps({"campos": {
        "nivel": "alto", "senales": {"$contiene": "4_letras"}, "citas": {"$no_vacio": True}}}))
    bien = _invocacion(json.dumps({"nivel": "alto", "citas": [{"documento_id": "D1"}],
                                   "senales": [{"senal_id": "eufemismo_empresa_4_letras"}]}))
    mal = _invocacion(json.dumps({"nivel": "medio", "citas": [], "senales": []}))
    r = metrica.campos_esperados(None, [bien], [esperado])
    assert r.overall_score == 1.0 and r.overall_eval_status == EvalStatus.PASSED
    r = metrica.campos_esperados(None, [mal], [esperado])
    assert r.overall_score == 0.0 and r.overall_eval_status == EvalStatus.FAILED
    assert len(r.per_invocation_results) == 1
    assert {s.rubric_id for s in r.per_invocation_results[0].rubric_scores} == {
        "nivel", "senales", "citas"}


def test_metrica_salida_que_no_es_json_falla():
    esperado = _invocacion(json.dumps({"campos": {"accion": "baja"}}))
    r = metrica.campos_esperados(None, [_invocacion("no es json")], [esperado])
    assert r.overall_score == 0.0


def test_metrica_camino():
    sin_llm = _invocacion(json.dumps({"llama_modelo": False}))
    con_llm = _invocacion(json.dumps({"llama_modelo": True}))
    assert metrica.camino_esperado(None, [_invocacion("{}", 0)], [sin_llm]).overall_score == 1.0
    assert metrica.camino_esperado(None, [_invocacion("{}", 2)], [sin_llm]).overall_score == 0.0
    assert metrica.camino_esperado(None, [_invocacion("{}", 1)], [con_llm]).overall_score == 1.0


def test_adk_eval_juez_por_regla_sin_modelo():
    """AgentEvaluator corre de punta a punta el paquete del Juez en los casos que decide una
    regla: el nodo emitir_salida corre aunque la ruta "regla" no tenga destino."""
    from evals.adk.juez.agent import root_agent

    es = EvalSet.model_validate_json(
        (CARPETA / "juez" / "juez.evalset.json").read_text(encoding="utf-8"))
    es.eval_cases = [c for c in es.eval_cases if c.eval_id in ESTADO_REGLA]
    cfg = EvalConfig.model_validate_json((CARPETA / "test_config.json").read_text())
    # Lanza AssertionError si alguna métrica no llega al umbral.
    asyncio.run(AgentEvaluator.evaluate_eval_set(
        root_agent, es, eval_config=cfg, num_runs=1, print_detailed_results=False))
