"""Modo simulado (TRAVEL-014, AC-19): sin Ollama, el mismo mensaje da la misma respuesta y los mismos tokens."""

from datetime import UTC, datetime

import httpx
import pytest
import requests
from fastapi.testclient import TestClient

from app.session.token_usage import spent_tokens


def test_mock_mode_needs_no_ollama_and_is_deterministic(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    # Ollama parado: cualquier llamada HTTP saliente (requests o httpx, los dos clientes del agente) falla
    def no_network(*args: object, **kwargs: object) -> None:
        raise ConnectionError("Ollama parado")

    for name in ("get", "post"):
        monkeypatch.setattr(requests, name, no_network)
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", no_network)

    answers = []
    for session_id in ("s-001", "s-002"):
        response = client.post(
            f"/sessions/{session_id}/messages",
            headers={"X-Client-Id": "C-001"},
            json={"message": "¿Qué reservas tengo?"},
        )
        assert response.status_code == 200
        answers.append(response.json())

    assert answers[0]["answer"] == answers[1]["answer"]
    assert answers[0]["metrics"]["total_tokens"] == answers[1]["metrics"]["total_tokens"] == 1_500
    assert spent_tokens("C-001", datetime.now(UTC).date()) == 3_000
