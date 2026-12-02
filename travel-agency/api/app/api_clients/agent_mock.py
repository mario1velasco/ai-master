"""Agente simulado determinista para tests, CI y demos sin Ollama (como `app/llm/mock.py` de triage).

Desvío: sustituye al agente entero (`agent.respond()`), no a una llamada al modelo: el LLM no vive en la API.
"""

from contracts.agent import AgentAnswer, AgentStatus, Session
from contracts.metrics import AgentMetrics, Component, FinishReason, LlmCallMetrics, LlmProvider, LlmPurpose
from telemetry import span

# Tokens fijos de la llamada simulada al modelo: así el límite por cliente (LLM10) se prueba sin Ollama (AC-19)
MOCK_INPUT_TOKENS = 1_000
MOCK_OUTPUT_TOKENS = 500


def mock_respond(question: str, session: Session) -> AgentAnswer:
    """Responde siempre lo mismo para el mismo cliente, sin modelo ni base de datos.

    Abre su `agent.respond` como el agente real (`respond.py`), para que cuelgue del evento de la API (AC-20), y dentro
    una llamada simulada al modelo (`llm.agent`, `provider: mock`) con tokens fijos, de donde la API los cuenta.
    """
    with span("agent.respond", component=Component.agent, metrics_cls=AgentMetrics, input_text=question) as s:
        with span("llm.agent", component=Component.agent, metrics_cls=LlmCallMetrics) as llm:
            llm.fields = {
                "provider": LlmProvider.mock,
                "model": "mock",
                "purpose": LlmPurpose.answer,
                "temperature": 0.0,
                "max_tokens": MOCK_OUTPUT_TOKENS,
                "structured_output": False,
                "input_tokens": MOCK_INPUT_TOKENS,
                "output_tokens": MOCK_OUTPUT_TOKENS,
                "finish_reason": FinishReason.stop,
            }
        s.fields = {
            "iterations": 1,
            "llm_call_count": 1,
            "tool_call_count": 0,
            "input_tokens": MOCK_INPUT_TOKENS,
            "output_tokens": MOCK_OUTPUT_TOKENS,
            "llm_ms": 0.0,
            "tools_ms": 0.0,
            "answered_without_data": True,
        }
    return AgentAnswer(
        answer=f"Respuesta simulada para {session.client_id}.",
        status=AgentStatus.ok,
        answered_without_data=True,
        trace_id=s.trace_id,
        metrics=s.metrics if isinstance(s.metrics, AgentMetrics) else None,
    )
