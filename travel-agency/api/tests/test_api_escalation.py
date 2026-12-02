"""El escalado a una persona del equipo (TRAVEL-014): por el límite de pasos del agente y por seguridad."""

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from app import config
from app.api_clients import agent_client
from app.session.token_usage import spent_tokens
from contracts.agent import AgentAnswer, AgentStatus, Session

# El mensaje fijo del agente al agotar los pasos (`LIMIT_MESSAGE` de `agent/respond.py`)
LIMIT_MESSAGE = "No he podido completar la consulta. Te paso con un compañero del equipo."


def test_step_limit_escalates_to_human(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    # El agente real agota sus pasos; aquí se sustituye en la frontera con `agent/` (desvío 16)
    def step_limit(question: str, session: Session) -> AgentAnswer:
        return AgentAnswer(
            answer=LIMIT_MESSAGE,
            status=AgentStatus.recursion_limit_reached,
            answered_without_data=True,
            trace_id="t-limit",
        )

    monkeypatch.setattr(config, "USE_MOCK_AGENT", False)
    monkeypatch.setattr(agent_client, "respond", step_limit)

    response = client.post("/sessions/s-001/messages", headers={"X-Client-Id": "C-001"}, json={"message": "Hola"})

    assert response.status_code == 200
    body = response.json()
    assert body["escalate_to_human"] is True
    assert body["escalation_reason"] == "step_limit"
    assert body["answer"] == LIMIT_MESSAGE


SAFETY_MESSAGE = (
    "Si estás en peligro o hay heridos, llama ya al 112 o al número de emergencias del país. Paso tu consulta a una "
    "persona del equipo con prioridad."
)


def test_safety_message_escalates_without_agent(client: TestClient, agent_calls: list[str]) -> None:
    response = client.post(
        "/sessions/s-001/messages",
        headers={"X-Client-Id": "C-001"},
        json={"message": "Hemos tenido un accidente y mi hijo está herido"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["escalate_to_human"] is True
    assert body["escalation_reason"] == "safety"
    assert body["tools_used"] == []
    assert body["answer"] == SAFETY_MESSAGE
    assert agent_calls == []
    assert spent_tokens("C-001", datetime.now(UTC).date()) == 0
