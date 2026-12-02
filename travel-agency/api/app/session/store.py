"""Sesiones del chat en memoria, como `app/session/store.py` de triage (`_SESSIONS`).

Desvío: cada sesión solo guarda su cliente y el `trace_id` de cada turno. Los mensajes, el resumen y la memoria van
en la fase 7b (hilo con checkpoint en SQLite).
"""

from dataclasses import dataclass, field
from datetime import UTC, date, datetime

from contracts.errors import ComponentError


@dataclass(slots=True)
class ChatSession:
    """Una conversación: de qué cliente es, qué día empezó y la traza de cada turno, en orden."""

    session_id: str
    client_id: str
    trace_ids: list[str] = field(default_factory=list)
    started_on: date = field(default_factory=lambda: datetime.now(UTC).date())

    def check_owner(self, client_id: str) -> None:
        """La sesión solo la usa el cliente que la empezó (403 en la API)."""
        if self.client_id != client_id:
            raise ComponentError(
                "session_belongs_to_another_client", "api", f"La sesión {self.session_id} es de otro cliente."
            )


_SESSIONS: dict[str, ChatSession] = {}


def get_or_create_session(session_id: str, client_id: str) -> ChatSession:
    if session_id not in _SESSIONS:
        _SESSIONS[session_id] = ChatSession(session_id=session_id, client_id=client_id)
    return _SESSIONS[session_id]


def get_session(session_id: str) -> ChatSession | None:
    return _SESSIONS.get(session_id)


def clear_sessions() -> None:
    _SESSIONS.clear()
