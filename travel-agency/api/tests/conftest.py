from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import config

# Como `tests/test_api.py` de triage: el modo simulado se fuerza antes de importar la app, diga lo que diga
# `config.yml`, para que ningún test llame al modelo real.
config.USE_MOCK_AGENT = True

from app.main import app  # noqa: E402
from app.session.store import clear_sessions  # noqa: E402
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
    """La API con las sesiones vacías (`setup_function` de triage)."""
    clear_sessions()
    return TestClient(app)
