"""La salud de la API (TRAVEL-014, AC-2): `GET /health` sin llamar a ningún modelo."""

import pytest
import requests
from fastapi.testclient import TestClient

from app import config


@pytest.mark.parametrize(("use_mock", "ollama"), [(False, "unavailable"), (True, "mock")])
def test_health_reports_api_and_dependencies(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, use_mock: bool, ollama: str
) -> None:
    # Ollama parado: cualquier petición HTTP falla al conectar
    def ollama_down(*args: object, **kwargs: object) -> requests.Response:
        raise requests.ConnectionError("Ollama parado")

    monkeypatch.setattr(requests, "get", ollama_down)
    monkeypatch.setattr(config, "USE_MOCK_AGENT", use_mock)

    response = client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["use_mock"] is use_mock
    assert body["prompt_version"]
    assert body["rules_version"]
    assert body["database"] == "ok"
    assert body["ollama"] == ollama
