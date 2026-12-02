"""Elige el agente real o el simulado, como `get_structured_llm_reply` de `services/llm_service.py` de triage."""

from app import config
from app.api_clients import agent_client
from app.api_clients.agent_mock import mock_respond
from contracts.agent import AgentAnswer, Session


def get_agent_answer(question: str, session: Session) -> AgentAnswer:
    if config.USE_MOCK_AGENT:
        return mock_respond(question, session)
    return agent_client.respond(question, session)
