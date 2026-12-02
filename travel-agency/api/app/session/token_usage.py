"""Tokens gastados por cliente y día UTC, en memoria (LLM10 del tema 9 S2: «no hay límite de coste ni de peticiones
por cliente»).

Desvío 1: en clase no hay límite por cliente. Vive en memoria, como `_SESSIONS`: si se reinicia la API, vuelve a 0.
"""

from datetime import date

from contracts.metrics import Component, LlmCallMetrics
from telemetry import events_path, read_events

_SPENT: dict[tuple[str, date], int] = {}


def spent_tokens(client_id: str, day: date) -> int:
    return _SPENT.get((client_id, day), 0)


def add_tokens(client_id: str, day: date, tokens: int) -> None:
    _SPENT[(client_id, day)] = spent_tokens(client_id, day) + tokens


def clear_token_usage() -> None:
    _SPENT.clear()


def turn_tokens(trace_id: str, day: date) -> int:
    """Lo que pagó la pregunta: las llamadas al modelo del agente y las de text2sql de su traza (`logs/agent/` y
    `logs/text2sql/`), entrada más salida. Lo mismo que mide `_measures()` de `agent.evaluation`, sin depender de
    `evaluation/` (que es para los exámenes, no para lo que corre en cada petición).
    """
    return sum(
        event.metrics.input_tokens + event.metrics.output_tokens
        for component in (Component.agent, Component.text2sql)
        for event in read_events(events_path(component, day))
        if event.metrics.trace_id == trace_id and isinstance(event.metrics, LlmCallMetrics)
    )
