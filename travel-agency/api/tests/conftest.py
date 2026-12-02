from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import config

# Como `tests/test_api.py` de triage: el modo simulado se fuerza antes de importar la app, diga lo que diga
# `config.yml`, para que ningún test llame al modelo real.
config.USE_MOCK_AGENT = True

from app.api_clients import agent_client  # noqa: E402
from app.api_clients.agent_mock import mock_respond  # noqa: E402
from app.main import app  # noqa: E402
from app.services import agent_service  # noqa: E402
from app.session.store import clear_sessions  # noqa: E402
from app.session.token_usage import clear_token_usage  # noqa: E402
from contracts.agent import AgentAnswer, Session  # noqa: E402
from contracts.errors import ComponentError  # noqa: E402
from telemetry import close_log_files, configure, get_config  # noqa: E402


@pytest.fixture(autouse=True)
def log_dir(tmp_path: Path) -> Iterator[Path]:
    """Cada test escribe su telemetría en su carpeta temporal, en modo estricto (como en `agent/tests`)."""
    previous = get_config()
    configure(log_dir=tmp_path, environment="test", strict=True)
    yield tmp_path
    close_log_files()
    configure(log_dir=previous.log_dir, environment=previous.environment, strict=previous.strict)


@pytest.fixture
def client() -> TestClient:
    """La API con las sesiones y los tokens gastados vacíos (`setup_function` de triage)."""
    clear_sessions()
    clear_token_usage()
    return TestClient(app)


@pytest.fixture
def agent_calls(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Apunta las preguntas que llegan al agente simulado, para comprobar cuándo no se le llama."""
    calls: list[str] = []

    def spy(question: str, session: Session) -> AgentAnswer:
        calls.append(question)
        return mock_respond(question, session)

    monkeypatch.setattr(agent_service, "mock_respond", spy)
    return calls


@pytest.fixture
def agent_error(monkeypatch: pytest.MonkeyPatch) -> Callable[[str, str], None]:
    """Cambia el agente real por uno que lanza el `ComponentError` pedido, en la frontera con `agent/` (desvío 16)."""

    def failing_agent(code: str, component: str) -> None:
        def respond(question: str, session: Session) -> AgentAnswer:
            raise ComponentError(code, component, f"Error simulado: {code}.")

        monkeypatch.setattr(config, "USE_MOCK_AGENT", False)
        monkeypatch.setattr(agent_client, "respond", respond)

    return failing_agent
