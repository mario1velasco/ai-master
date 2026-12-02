"""El chat por HTTP (TRAVEL-014): `POST /sessions/{session_id}/messages` con el agente simulado."""

from fastapi.testclient import TestClient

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
