"""El límite de tokens por cliente y día (TRAVEL-014, LLM10): AC-7, AC-8 y AC-15.

El agente simulado gasta 1.500 tokens por turno (1.000 de entrada y 500 de salida).
"""

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from app.session.token_usage import add_tokens, spent_tokens

QUESTION = {"message": "¿Qué reservas tengo?"}


def _today() -> datetime:
    return datetime.now(UTC)


def test_turn_crossing_the_limit_is_answered(client: TestClient) -> None:
    add_tokens("C-001", _today().date(), 49_000)

    response = client.post("/sessions/s-001/messages", headers={"X-Client-Id": "C-001"}, json=QUESTION)

    assert response.status_code == 200
    assert spent_tokens("C-001", _today().date()) == 50_500


def test_limit_is_per_client_and_per_day(client: TestClient) -> None:
    add_tokens("C-001", _today().date(), 50_000)

    response = client.post("/sessions/s-002/messages", headers={"X-Client-Id": "C-002"}, json=QUESTION)

    assert response.status_code == 200
    # Al día siguiente (UTC), C-001 empieza de cero
    assert spent_tokens("C-001", (_today() + timedelta(days=1)).date()) == 0


def test_exhausted_limit_rejects_without_agent(client: TestClient, agent_calls: list[str]) -> None:
    add_tokens("C-001", _today().date(), 50_000)

    response = client.post("/sessions/s-001/messages", headers={"X-Client-Id": "C-001"}, json=QUESTION)

    assert response.status_code == 429
    assert response.json()["detail"]["code"] == "daily_token_limit"
    assert agent_calls == []
    assert spent_tokens("C-001", _today().date()) == 50_000
