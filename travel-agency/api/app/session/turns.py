"""Un turno a la vez por cliente y por sesión (AC-21), como `busy.acquire(blocking=False)` → 429 de
`05_rag_langchain/clases/07-RAG/src/umbra/api/server.py` (tema 5).

Desvío: UMBRA tiene un solo semáforo para toda la API; aquí se marca cada cliente y cada sesión con un turno en marcha,
así que dos clientes en dos sesiones siguen en paralelo (AC-9). Evita que un cliente pierda sumas de tokens con dos
turnos a la vez y que dos clientes estrenen a la vez la misma sesión.
"""

import threading
from collections.abc import Generator
from contextlib import contextmanager

from contracts.errors import ComponentError

TURN_IN_PROGRESS_MESSAGE = "Ya estoy contestando tu mensaje anterior. Espera a la respuesta y vuelve a escribir."

_LOCK = threading.Lock()
_BUSY: set[tuple[str, str]] = set()


@contextmanager
def turn_slot(client_id: str, session_id: str) -> Generator[None]:
    """Ocupa el cliente y la sesión mientras dura el `with`; si alguno ya tiene un turno en marcha, 429."""
    keys = {("client", client_id), ("session", session_id)}
    with _LOCK:
        if keys & _BUSY:
            raise ComponentError("turn_in_progress", "api", TURN_IN_PROGRESS_MESSAGE)
        _BUSY.update(keys)
    try:
        yield
    finally:
        with _LOCK:
            _BUSY.difference_update(keys)
