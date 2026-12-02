"""Un turno del chat, como `process_event` de `services/event_service.py` de triage: sesión → agente → respuesta."""

from app.dto import MessageRequest, MessageResponse
from app.services.agent_service import get_agent_answer
from app.session.store import get_or_create_session, get_session
from contracts.agent import Session
from contracts.errors import ComponentError


def process_message(session_id: str, client_id: str, request: MessageRequest) -> MessageResponse:
    existing = get_session(session_id)
    if existing is not None and existing.client_id != client_id:
        raise ComponentError("session_belongs_to_another_client", "api", f"La sesión {session_id} es de otro cliente.")
    answer = get_agent_answer(request.message, Session(client_id=client_id))
    # La sesión se crea cuando el agente contesta: si falla (p. ej., un cliente que no existe) no queda nada
    session = get_or_create_session(session_id, client_id)
    session.trace_ids.append(answer.trace_id)
    return MessageResponse(
        session_id=session_id,
        answer=answer.answer,
        status=answer.status,
        answered_without_data=answer.answered_without_data,
        sources=answer.sources,
        tools_used=answer.tools_used,
        escalate_to_human=False,
        versions=answer.versions,
        trace_id=answer.trace_id,
        metrics=answer.metrics,
    )
