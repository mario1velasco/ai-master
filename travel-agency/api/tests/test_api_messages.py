"""El chat por HTTP (TRAVEL-014): `POST /sessions/{session_id}/messages` con el agente simulado."""

from collections.abc import Callable
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from app import config
from app.api_clients import agent_client
from app.session.store import get_session
from app.session.token_usage import spent_tokens
from contracts.agent import AgentAnswer, Session
from contracts.errors import ComponentError
from contracts.metrics import Component
from telemetry import events_path, read_events

C001 = {"X-Client-Id": "C-001"}


def test_message_answered_with_header_client(client: TestClient) -> None:
    response = client.post("/sessions/s-001/messages", headers=C001, json={"message": "¿Qué reservas tengo?"})

    assert response.status_code == 200
    body = response.json()
    assert body["session_id"] == "s-001"
    assert body["status"] == "ok"
    assert body["escalate_to_human"] is False
    assert body["escalation_reason"] is None
    for field in ("answer", "answered_without_data", "sources", "tools_used", "versions", "trace_id", "metrics"):
        assert field in body
    # El agente simulado contesta para el cliente que recibió en la sesión
    assert "C-001" in body["answer"]


def test_message_without_client_header_is_rejected(client: TestClient, agent_calls: list[str]) -> None:
    response = client.post("/sessions/s-001/messages", json={"message": "¿Qué reservas tengo?"})

    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "missing_client"
    assert agent_calls == []
    assert get_session("s-001") is None


def test_empty_message_is_rejected(client: TestClient, agent_calls: list[str]) -> None:
    client.post("/sessions/s-001/messages", headers=C001, json={"message": "¿Qué reservas tengo?"})

    response = client.post("/sessions/s-001/messages", headers=C001, json={"message": ""})

    assert response.status_code == 422
    # La sesión se queda con el único turno que se contestó
    assert agent_calls == ["¿Qué reservas tengo?"]
    session = get_session("s-001")
    assert session is not None
    assert len(session.trace_ids) == 1


def test_unknown_client_is_rejected(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    # El agente real comprueba que el cliente existe; aquí se sustituye en la frontera con `agent/` (desvío 16)
    def unknown_client(question: str, session: Session) -> AgentAnswer:
        raise ComponentError("unknown_client", "agent", f"El cliente {session.client_id} no existe.")

    monkeypatch.setattr(config, "USE_MOCK_AGENT", False)
    monkeypatch.setattr(agent_client, "respond", unknown_client)

    response = client.post("/sessions/s-001/messages", headers={"X-Client-Id": "C-9999"}, json={"message": "Hola"})

    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "unknown_client"
    assert get_session("s-001") is None


def test_other_client_session_is_forbidden(client: TestClient, agent_calls: list[str]) -> None:
    client.post("/sessions/s-001/messages", headers=C001, json={"message": "¿Qué reservas tengo?"})

    response = client.post("/sessions/s-001/messages", headers={"X-Client-Id": "C-002"}, json={"message": "¿Y yo?"})

    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "session_belongs_to_another_client"
    assert agent_calls == ["¿Qué reservas tengo?"]
    session = get_session("s-001")
    assert session is not None
    assert session.client_id == "C-001"
    assert len(session.trace_ids) == 1


@pytest.mark.parametrize(
    ("code", "http_status"),
    [("ollama_unavailable", 503), ("ollama_timeout", 504), ("model_not_installed", 502), ("ollama_error", 502)],
)
def test_agent_error_translated_to_http(
    client: TestClient, agent_error: Callable[[str, str], None], code: str, http_status: int
) -> None:
    agent_error(code, "ollama")

    response = client.post("/sessions/s-001/messages", headers=C001, json={"message": "¿Qué reservas tengo?"})

    assert response.status_code == http_status
    assert response.json() == {"detail": {"code": code, "component": "ollama", "message": f"Error simulado: {code}."}}
    assert get_session("s-001") is None
    # El evento de la API queda como error, con el código del agente
    [event] = read_events(events_path(Component.api, datetime.now(UTC).date()))
    assert event.metrics.status == "error"
    assert event.metrics.error_type == code
    assert spent_tokens("C-001", datetime.now(UTC).date()) == 0


def test_blank_message_is_rejected(client: TestClient, agent_error: Callable[[str, str], None]) -> None:
    # El agente real quita los espacios y lanza `empty_question`; aquí se sustituye en la frontera (desvío 16)
    agent_error("empty_question", "agent")

    response = client.post("/sessions/s-001/messages", headers=C001, json={"message": "   "})

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "empty_question"
    assert get_session("s-001") is None
