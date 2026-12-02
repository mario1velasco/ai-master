"""Un turno del chat, como `process_event` de `services/event_service.py` de triage: sesión → agente → respuesta."""

from datetime import UTC, datetime

from app import config
from app.domain.rules import SAFETY_MESSAGE, escalation_reason, limit_reached, mentions_danger
from app.dto import MessageRequest, MessageResponse
from app.services.agent_service import get_agent_answer
from app.session.store import get_or_create_session, get_session
from app.session.token_usage import add_tokens, spent_tokens, turn_tokens
from app.session.turns import turn_slot
from contracts.agent import AgentStatus, Session
from contracts.errors import ComponentError
from contracts.metrics import EscalationReason, Versions
from telemetry import current_trace_id


def process_message(session_id: str, client_id: str, request: MessageRequest) -> MessageResponse:
    # Un turno a la vez por cliente y por sesión (AC-21). El dueño se mira ya con la sesión ocupada: si se mirara
    # antes, otro cliente podría estrenarla entre la comprobación y el turno
    with turn_slot(client_id, session_id):
        return _answer_turn(session_id, client_id, request)


def _answer_turn(session_id: str, client_id: str, request: MessageRequest) -> MessageResponse:
    """Dueño → seguridad → límite de tokens → agente → escalado."""
    existing = get_session(session_id)
    if existing is not None:
        existing.check_owner(client_id)
    if mentions_danger(request.message):
        return _safety_response(session_id, client_id)
    today = datetime.now(UTC).date()
    if limit_reached(spent_tokens(client_id, today), config.DAILY_TOKEN_LIMIT):
        raise ComponentError(
            "daily_token_limit", "api", "Has llegado al límite de uso de hoy. Vuelve a escribir mañana."
        )
    try:
        answer = get_agent_answer(request.message, Session(client_id=client_id))
    finally:
        # Lo que gastó el turno, también si falló a medias: si no, repetir peticiones que fallan saltaría el límite.
        # Se busca por la traza abierta (la de la API), de la que cuelgan los eventos del agente y de text2sql
        add_tokens(client_id, today, turn_tokens(current_trace_id() or "", today))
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


def _safety_response(session_id: str, client_id: str) -> MessageResponse:
    """Un mensaje que habla de un peligro: se escala con el mensaje fijo, sin llamar al agente (AC-5).

    El turno queda en la sesión con la traza de la API, que es la única que tiene (no hay `agent.respond`).
    """
    trace_id = current_trace_id() or ""
    get_or_create_session(session_id, client_id).trace_ids.append(trace_id)
    return MessageResponse(
        session_id=session_id,
        answer=SAFETY_MESSAGE,
        status=AgentStatus.ok,
        answered_without_data=True,
        sources=[],
        tools_used=[],
        escalate_to_human=True,
        escalation_reason=EscalationReason.safety,
        versions=Versions(rules_version=config.RULES_VERSION),
        trace_id=trace_id,
        metrics=None,
    )
