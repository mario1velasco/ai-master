"""Los eventos de telemetría que lee la API: los de un turno (`/trace`, tokens) y los de un día (`/alerts`).

Un turno deja eventos en `logs/api/`, `logs/agent/`, `logs/text2sql/` y, desde la fase 8, `logs/rag/`; todos con el
mismo `trace_id`. Ningún texto: solo métricas.
"""

from datetime import date

from contracts.metrics import Component
from telemetry import Event, events_path, read_events

TURN_COMPONENTS = (Component.api, Component.agent, Component.text2sql, Component.rag)


def day_events(day: date) -> list[Event]:
    """Todos los eventos de un día de los componentes de un turno."""
    return [event for component in TURN_COMPONENTS for event in read_events(events_path(component, day))]


def trace_events(trace_ids: set[str], day: date) -> list[Event]:
    """Los de un día que son de esas trazas."""
    return [event for event in day_events(day) if event.metrics.trace_id in trace_ids]
