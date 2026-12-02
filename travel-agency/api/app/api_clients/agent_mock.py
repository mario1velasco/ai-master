"""Agente simulado determinista para tests, CI y demos sin Ollama (como `app/llm/mock.py` de triage).

Desvío: sustituye al agente entero (`agent.respond()`), no a una llamada al modelo: el LLM no vive en la API.
"""

from contracts.agent import AgentAnswer, AgentStatus, Session
from contracts.metrics import AgentMetrics, Component
from telemetry import span


def mock_respond(question: str, session: Session) -> AgentAnswer:
    """Responde siempre lo mismo para el mismo cliente, sin modelo ni base de datos.

    Abre su `agent.respond` como el agente real (`respond.py`), para que cuelgue del evento de la API (AC-20).
    """
    with span("agent.respond", component=Component.agent, metrics_cls=AgentMetrics, input_text=question) as s:
        s.fields = {
            "iterations": 0,
            "llm_call_count": 0,
            "tool_call_count": 0,
            "input_tokens": 0,
            "output_tokens": 0,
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
