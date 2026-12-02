"""El límite de tokens por cliente y día (TRAVEL-014, LLM10): AC-7, AC-8, AC-15 y un turno fallido (AC-18).

El agente simulado gasta 1.500 tokens por turno (1.000 de entrada y 500 de salida).
"""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app import config
from app.api_clients import agent_client
from app.session.token_usage import add_tokens, spent_tokens
from contracts.agent import AgentAnswer, Session
from contracts.errors import ComponentError
from contracts.metrics import Component, FinishReason, LlmCallMetrics, LlmProvider, LlmPurpose
from telemetry import span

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


def test_failed_turn_counts_the_tokens_it_spent(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    # El agente llama una vez al modelo (800 tokens) y después Ollama deja de contestar
    def spends_then_fails(question: str, session: Session) -> AgentAnswer:
        with span("llm.agent", component=Component.agent, metrics_cls=LlmCallMetrics) as llm:
            llm.fields = {
                "provider": LlmProvider.ollama,
                "model": "qwen3:4b-instruct",
                "purpose": LlmPurpose.route_tool,
                "temperature": 0.0,
                "max_tokens": 1024,
                "structured_output": False,
                "input_tokens": 700,
                "output_tokens": 100,
                "finish_reason": FinishReason.stop,
            }
        raise ComponentError("ollama_timeout", "ollama", "qwen3:4b-instruct no respondió.")

    monkeypatch.setattr(config, "USE_MOCK_AGENT", False)
    monkeypatch.setattr(agent_client, "respond", spends_then_fails)

    response = client.post("/sessions/s-001/messages", headers={"X-Client-Id": "C-001"}, json=QUESTION)

    assert response.status_code == 504
    assert spent_tokens("C-001", _today().date()) == 800
