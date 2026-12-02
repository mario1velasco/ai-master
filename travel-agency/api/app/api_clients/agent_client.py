"""Único módulo de la API que importa el paquete `agent/` (como `api_clients/anthropic_client.py` de triage).

Si cambia cómo se llama al agente, solo cambia este archivo (`final-proyect/README.md` del tema 3: main → service →
API client).
"""

from agent import respond as agent_respond
from contracts.agent import AgentAnswer, Session
from database.semantic_layer import open_db


def respond(question: str, session: Session) -> AgentAnswer:
    """Un turno del agente real con el cliente de la sesión.

    Abre la base para este turno: la conexión compartida entre turnos se decide en el AC-9 de TRAVEL-014.
    """
    con = open_db()
    try:
        return agent_respond(question, con=con, session=session)
    finally:
        con.close()
