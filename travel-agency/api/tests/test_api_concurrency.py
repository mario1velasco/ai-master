"""Turnos a la vez (TRAVEL-014): AC-9 (dos clientes no se mezclan) y AC-21 (un turno a la vez por cliente y sesión)."""

import threading

import duckdb
import pytest
from fastapi.testclient import TestClient

from app import config
from app.api_clients import agent_client
from app.session.store import get_session
from contracts.agent import AgentAnswer, AgentStatus, Session
from database.client_filter import open_client_filtered_connection
from telemetry import current_trace_id


def test_concurrent_turns_of_two_clients_do_not_mix(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    # Como la capa 2 del agente real: cada turno abre su vista filtrada sobre la conexión que le da la API. La barrera
    # obliga a que las dos estén abiertas a la vez antes de consultar (con una conexión compartida, se pisarían).
    both_open = threading.Barrier(2, timeout=30)
    seen: dict[str, set[str]] = {}

    def filtered_agent(question: str, *, con: duckdb.DuckDBPyConnection, session: Session) -> AgentAnswer:
        with open_client_filtered_connection(con, session.client_id) as turn_con:
            both_open.wait()
            rows = turn_con.execute("SELECT DISTINCT cliente_id FROM v_reservas_cliente").fetchall()
            seen[session.client_id] = {row[0] for row in rows}
            both_open.wait()  # ninguno cierra (ni borra su esquema) hasta que los dos han consultado
        return AgentAnswer(
            answer="ok", status=AgentStatus.ok, answered_without_data=False, trace_id=current_trace_id() or ""
        )

    monkeypatch.setattr(config, "USE_MOCK_AGENT", False)
    monkeypatch.setattr(agent_client, "agent_respond", filtered_agent)
    statuses: dict[str, int] = {}

    def send(client_id: str, session_id: str) -> None:
        response = client.post(
            f"/sessions/{session_id}/messages", headers={"X-Client-Id": client_id}, json={"message": "Mis reservas"}
        )
        statuses[client_id] = response.status_code

    threads = [threading.Thread(target=send, args=args) for args in (("C-001", "s-001"), ("C-002", "s-002"))]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)

    assert statuses == {"C-001": 200, "C-002": 200}
    assert seen == {"C-001": {"C-001"}, "C-002": {"C-002"}}


def test_second_message_during_a_turn_is_rejected(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    started, release = threading.Event(), threading.Event()
    calls: list[str] = []

    def slow_agent(question: str, session: Session) -> AgentAnswer:
        calls.append(session.client_id)
        started.set()
        release.wait(timeout=30)  # el turno sigue en marcha hasta que el test lo suelta
        return AgentAnswer(answer="ok", status=AgentStatus.ok, answered_without_data=True, trace_id="t-slow")

    monkeypatch.setattr(config, "USE_MOCK_AGENT", False)
    monkeypatch.setattr(agent_client, "respond", slow_agent)
    first: dict[str, int] = {}
    thread = threading.Thread(
        target=lambda: first.update(
            status=client.post(
                "/sessions/s-001/messages", headers={"X-Client-Id": "C-001"}, json={"message": "Hola"}
            ).status_code
        )
    )
    thread.start()
    assert started.wait(timeout=30)

    # El mismo cliente desde otra sesión, y otro cliente en la misma sesión
    same_client = client.post("/sessions/s-002/messages", headers={"X-Client-Id": "C-001"}, json={"message": "Hola"})
    same_session = client.post("/sessions/s-001/messages", headers={"X-Client-Id": "C-002"}, json={"message": "Hola"})
    release.set()
    thread.join(timeout=30)

    for response in (same_client, same_session):
        assert response.status_code == 429
        assert response.json()["detail"]["code"] == "turn_in_progress"
    assert first == {"status": 200}
    assert calls == ["C-001"]
    assert get_session("s-002") is None
