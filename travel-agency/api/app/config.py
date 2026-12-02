"""Única fuente de verdad de la configuración de la API: `config.yml` (como `app/config.py` de triage).

Desvío: sin `python-dotenv`. En este proyecto ningún paquete carga su `.env`; las URL y los modelos de Ollama los lee
el paquete `agent/` de las variables de entorno (`uv run --env-file api/.env …`).
"""

from pathlib import Path
from typing import Any

import yaml

_CONFIG_PATH = Path(__file__).resolve().parent.parent / "config.yml"


def _load_app_config() -> dict[str, Any]:
    if not _CONFIG_PATH.exists():
        raise RuntimeError(f"config.yml no encontrado en {_CONFIG_PATH}")
    return yaml.safe_load(_CONFIG_PATH.read_text(encoding="utf-8"))


APP_CONFIG = _load_app_config()

APP_NAME = APP_CONFIG["app"]["name"]
APP_VERSION = APP_CONFIG["app"]["version"]
RULES_VERSION = APP_CONFIG["versions"]["rules_version"]
USE_MOCK_AGENT = bool(APP_CONFIG["agent"].get("use_mock", False))

DAILY_TOKEN_LIMIT = int(APP_CONFIG["limits"]["daily_tokens_per_client"])
ALERT_THRESHOLDS: dict[str, float] = {name: float(value) for name, value in APP_CONFIG["alerts"].items()}
