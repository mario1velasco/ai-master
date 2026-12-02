"""La traza de una sesión (TRAVEL-014): `GET /sessions/{session_id}/trace` con los eventos de cada turno."""

from fastapi.testclient import TestClient

C001 = {"X-Client-Id": "C-001"}
QUESTIONS = ["¿Qué reservas tengo?", "¿Y la de mayo?"]


def test_trace_has_events_of_each_turn(client: TestClient) -> None:
    turns = [client.post("/sessions/s-001/messages", headers=C001, json={"message": q}).json() for q in QUESTIONS]

    response = client.get("/sessions/s-001/trace", headers=C001)

    assert response.status_code == 200
    body = response.json()
    assert body["session_id"] == "s-001"
    # Una entrada por turno, en el orden en que llegaron
    assert [t["trace_id"] for t in body["turns"]] == [t["trace_id"] for t in turns]
    for turn in body["turns"]:
        events = turn["events"]
        assert {e["metrics"]["trace_id"] for e in events} == {turn["trace_id"]}
        # La API, el agente y su llamada (simulada) al modelo, ordenados por inicio
        assert [e["metrics"]["name"] for e in events] == ["api.post_message", "agent.respond", "llm.agent"]
        assert [e["metrics_type"] for e in events] == ["ApiMetrics", "AgentMetrics", "LlmCallMetrics"]
    # Ni las preguntas ni las respuestas
    for text in QUESTIONS + [t["answer"] for t in turns]:
        assert text not in response.text


def test_trace_of_unknown_session_is_not_found(client: TestClient) -> None:
    response = client.get("/sessions/s-404/trace", headers=C001)

    # El código distingue «la sesión no existe» de «la ruta no existe» (los dos son 404)
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "session_not_found"


def test_trace_of_other_client_session_is_forbidden(client: TestClient) -> None:
    client.post("/sessions/s-001/messages", headers=C001, json={"message": QUESTIONS[0]})

    response = client.get("/sessions/s-001/trace", headers={"X-Client-Id": "C-002"})

    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "session_belongs_to_another_client"
