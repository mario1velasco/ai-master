"""La traza de una sesión, como `read_case_trace` de triage y de tema 4 `Clases/04/app.py`.

Desvío 4: no hay una lista `session.trace` en memoria. Se monta con los eventos de telemetría de cada `trace_id` de la
sesión (todos los componentes: API, agente, llamadas al modelo, text2sql), que no guardan textos.
"""

from datetime import UTC, datetime, timedelta

from app.dto import TraceResponse, TraceTurn
from app.session.store import get_session
from contracts.errors import ComponentError
from contracts.metrics import Component
from telemetry import Event, events_path, read_events


def read_trace(session_id: str, client_id: str) -> TraceResponse:
    session = get_session(session_id)
    if session is None:
        raise ComponentError("session_not_found", "api", f"No hay ninguna sesión {session_id}.")
    session.check_owner(client_id)

    wanted = set(session.trace_ids)
    events: list[Event] = []
    day, today = session.started_on, datetime.now(UTC).date()
    while day <= today:
        for component in Component:
            events += [e for e in read_events(events_path(component, day)) if e.metrics.trace_id in wanted]
        day += timedelta(days=1)

    events.sort(key=lambda e: e.metrics.started_at)
    turns = [
        TraceTurn(trace_id=trace_id, events=[e for e in events if e.metrics.trace_id == trace_id])
        for trace_id in session.trace_ids
    ]
    return TraceResponse(session_id=session_id, turns=turns)
