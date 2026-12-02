"""Elige el agente real o el simulado, como `get_structured_llm_reply` de `services/llm_service.py` de triage."""

from app import config
from app.api_clients import agent_client
from app.api_clients.agent_mock import mock_respond
from contracts.agent import AgentAnswer, Session


def get_agent_answer(question: str, session: Session) -> AgentAnswer:
    if config.USE_MOCK_AGENT:
        return mock_respond(question, session)
    return agent_client.respond(question, session)


def health() -> dict[str, str]:
    """La versión del prompt y el estado de la base y de Ollama (`mock` en modo simulado: no se le llama)."""
    return {
        "prompt_version": agent_client.PROMPT_VERSION,
        "database": agent_client.database_status(),
        "ollama": "mock" if config.USE_MOCK_AGENT else agent_client.ollama_status(),
    }
