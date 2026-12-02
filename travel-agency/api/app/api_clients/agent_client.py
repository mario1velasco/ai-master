"""Único módulo de la API que importa el paquete `agent/` (como `api_clients/anthropic_client.py` de triage).

Si cambia cómo se llama al agente, solo cambia este archivo (`final-proyect/README.md` del tema 3: main → service →
API client).
"""

import requests

from agent import respond as agent_respond
from agent.model import base_url
from agent.prompt import PROMPT_VERSION
from contracts.agent import AgentAnswer, Session
from database.semantic_layer import open_db

__all__ = ["PROMPT_VERSION", "database_status", "ollama_status", "respond"]


def respond(question: str, session: Session) -> AgentAnswer:
    """Un turno del agente real con el cliente de la sesión.

    Abre la base para este turno: la conexión compartida entre turnos se decide en el AC-9 de TRAVEL-014.
    """
    con = open_db()
    try:
        return agent_respond(question, con=con, session=session)
    finally:
        con.close()


def database_status() -> str:
    """¿Se abre la base? Como `salud()` de `asistente/api.py` del tema 7 S3: cualquier error es «no»."""
    try:
        open_db().close()
    except Exception:  # noqa: BLE001
        return "error"
    return "ok"


def ollama_status() -> str:
    """¿Responde Ollama? Como `estado()` de `asistente/ollama.py` del tema 7 S3 (`/api/tags`, 5 s), sin el modelo."""
    try:
        requests.get(base_url() + "/api/tags", timeout=5)
    except requests.exceptions.RequestException:
        return "unavailable"
    return "ok"
