"""Un turno del chat, como `process_event` de `services/event_service.py` de triage: sesión → agente → respuesta."""

from app.domain.rules import escalation_reason
from app.dto import MessageRequest, MessageResponse
from app.services.agent_service import get_agent_answer
from app.session.store import get_or_create_session, get_session
from contracts.agent import Session


def process_message(session_id: str, client_id: str, request: MessageRequest) -> MessageResponse:
    existing = get_session(session_id)
    if existing is not None:
        existing.check_owner(client_id)
    answer = get_agent_answer(request.message, Session(client_id=client_id))
    # La sesión se crea cuando el agente contesta: si falla (p. ej., un cliente que no existe) no queda nada
    session = get_or_create_session(session_id, client_id)
    session.trace_ids.append(answer.trace_id)
    reason = escalation_reason(answer.status)
    return MessageResponse(
        session_id=session_id,
        answer=answer.answer,
        status=answer.status,
        answered_without_data=answer.answered_without_data,
        sources=answer.sources,
        tools_used=answer.tools_used,
        escalate_to_human=reason is not None,
        escalation_reason=reason,
        versions=answer.versions,
        trace_id=answer.trace_id,
        metrics=answer.metrics,
    )
