"""Las medidas de un intento salen de los eventos de su traza, no del resultado (desvío de TRAVEL-007)."""

from datetime import UTC, datetime

from contracts.metrics import BaseMetrics, Component
from telemetry import events_path, read_events


def trace_events(trace_id: str, *components: Component) -> list[BaseMetrics]:
    """Los eventos de una traza en los archivos de hoy de esos componentes (`logs/<componente>/`).

    Una pregunta al agente deja eventos en `logs/agent/` y, de sus `query_db`, en `logs/text2sql/`: todos con el
    mismo `trace_id`.
    """
    today = datetime.now(UTC).date()
    return [
        event.metrics
        for component in components
        for event in read_events(events_path(component, today))
        if event.metrics.trace_id == trace_id
    ]
