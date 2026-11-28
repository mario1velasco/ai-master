"""Las medidas de un intento salen de los eventos de su traza, no del resultado (desvío de TRAVEL-007)."""

from collections.abc import Iterable
from datetime import UTC, datetime
from typing import Any

from contracts.metrics import BaseMetrics, Component, LlmCallMetrics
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


def llm_usage(events: Iterable[BaseMetrics]) -> dict[str, Any]:
    """Lo que gastaron las llamadas al modelo de una traza: tokens de entrada y salida, y si hubo arranque en frío.

    `cold_start`: Ollama tuvo que cargar el modelo en memoria (`OllamaTimings.cold_start`, ~150 s en el primero): ese
    intento no entra en la latencia.
    """
    llm = [m for m in events if isinstance(m, LlmCallMetrics)]
    return {
        "cold_start": any(m.ollama is not None and m.ollama.cold_start for m in llm),
        "input_tokens": sum(m.input_tokens for m in llm),
        "output_tokens": sum(m.output_tokens for m in llm),
    }
