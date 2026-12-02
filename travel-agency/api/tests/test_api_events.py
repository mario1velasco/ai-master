"""El evento `api` de cada petición (TRAVEL-014, AC-20): raíz de su traza, sin el texto ni el cliente."""

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from app import config
from app.api_clients import agent_client
from contracts.agent import AgentAnswer, Session
from contracts.metrics import ApiMetrics, Component
from telemetry import events_path, read_events

QUESTION = "¿Qué reservas tengo?"


def _metrics(component: Component) -> list:
    return [event.metrics for event in read_events(events_path(component, datetime.now(UTC).date()))]


def test_message_event_is_trace_root(client: TestClient) -> None:
    client.post("/sessions/s-001/messages", headers={"X-Client-Id": "C-001"}, json={"message": QUESTION})

    [api] = _metrics(Component.api)
    assert isinstance(api, ApiMetrics)
    assert api.parent_span_id is None
    assert api.endpoint == "/sessions/{session_id}/messages"
    assert api.http_method == "POST"
    assert api.status_code == 200
    assert api.session_id == "s-001"
    assert api.escalated is False
    assert api.escalation_reason is None
    # El turno del agente cuelga del evento de la API, en la misma traza
    [agent] = [m for m in _metrics(Component.agent) if m.name == "agent.respond"]
    assert agent.parent_span_id == api.span_id
    assert agent.trace_id == api.trace_id


def test_event_keeps_no_message_text_nor_client(client: TestClient) -> None:
    client.post("/sessions/s-001/messages", headers={"X-Client-Id": "C-001"}, json={"message": QUESTION})

    for component in (Component.api, Component.agent):
        raw = events_path(component, datetime.now(UTC).date()).read_text(encoding="utf-8")
        assert QUESTION not in raw
        assert "C-001" not in raw


def test_every_request_leaves_an_api_event(client: TestClient) -> None:
    client.get("/health")
    client.post("/sessions/s-001/messages", json={"message": QUESTION})
    client.post("/sessions/s-001/messages", headers={"X-Client-Id": "C-001"}, json={"message": ""})

    events = [(m.endpoint, m.status_code) for m in _metrics(Component.api)]
    assert events == [
        ("/health", 200),
        ("/sessions/{session_id}/messages", 401),
        ("/sessions/{session_id}/messages", 422),
    ]


def test_unexpected_error_leaves_api_event(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    # Un fallo que no es un ComponentError (p. ej. un error de programación en el agente)
    def broken_agent(question: str, session: Session) -> AgentAnswer:
        raise RuntimeError("fallo inesperado")

    monkeypatch.setattr(config, "USE_MOCK_AGENT", False)
    monkeypatch.setattr(agent_client, "respond", broken_agent)
    server = TestClient(client.app, raise_server_exceptions=False)  # como un cliente de verdad: recibe el 500

    response = server.post("/sessions/s-001/messages", headers={"X-Client-Id": "C-001"}, json={"message": QUESTION})

    assert response.status_code == 500
    [api] = _metrics(Component.api)
    assert isinstance(api, ApiMetrics)
    assert api.status_code == 500
    assert api.status == "error"
    assert api.error_type == "RuntimeError"
    # Y cuenta como turno caído
    assert [a["signal"] for a in server.get("/alerts").json()["alerts"]] == ["availability"]
