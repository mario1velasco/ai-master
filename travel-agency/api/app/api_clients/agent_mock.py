"""Agente simulado determinista para tests, CI y demos sin Ollama (como `app/llm/mock.py` de triage).

Desvío: sustituye al agente entero (`agent.respond()`), no a una llamada al modelo: el LLM no vive en la API.
"""

from uuid import uuid4

from contracts.agent import AgentAnswer, AgentStatus, Session


def mock_respond(question: str, session: Session) -> AgentAnswer:
    """Responde siempre lo mismo para el mismo cliente, sin modelo ni base de datos."""
    return AgentAnswer(
        answer=f"Respuesta simulada para {session.client_id}.",
        status=AgentStatus.ok,
        answered_without_data=True,
        trace_id=uuid4().hex,
    )
