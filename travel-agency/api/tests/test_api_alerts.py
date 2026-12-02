"""Alertas (TRAVEL-014): AC-4 (cada señal con su gravedad), AC-10 (sin eventos, sin alertas) y AC-11 (arranque en frío).

Las reglas son las de `deber_base.py` del tema 9 S3, con gravedad, la ventana del día frente a la media de los 7 días
anteriores y sin el arranque en frío (§8.1 de su `explicacion-09.md`).
"""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.domain.alerts import DayMetrics, alerts
from contracts.metrics import (
    ApiMetrics,
    BaseMetrics,
    Component,
    FinishReason,
    LlmCallMetrics,
    LlmProvider,
    LlmPurpose,
    OllamaTimings,
)
from telemetry import Event, write_event

THRESHOLDS = {
    "latency_p95_s": 40.0,
    "availability": 0.99,
    "blocks_min": 3,
    "spike_factor": 3.0,
    "escalation_min_turns": 10,
    "escalation_max_rate": 0.5,
}
WEEK = [DayMetrics(tokens=10_000, blocks=1)] * 7  # la semana anterior: 10.000 tokens y 1 bloqueo al día


@pytest.mark.parametrize(
    ("today", "expected"),
    [
        # Latencia p95: aviso diario por encima de 40 s
        (DayMetrics(turns=20, escalated_turns=1, latency_p95_s=41.0), [("latency_p95", "daily")]),
        (DayMetrics(turns=20, escalated_turns=1, latency_p95_s=40.0), []),
        # Disponibilidad: aviso diario por debajo del 99 %; urgente si Ollama no respondió
        (DayMetrics(turns=100, escalated_turns=1, failed_turns=2), [("availability", "daily")]),
        (
            DayMetrics(turns=100, escalated_turns=1, failed_turns=2, ollama_unavailable=True),
            [("availability", "urgent")],
        ),
        (DayMetrics(turns=100, escalated_turns=1, failed_turns=1), []),
        # Bloqueos: urgente con 3 o más y 3 veces la media de la semana (1 al día)
        (DayMetrics(blocks=3), [("blocks", "urgent")]),
        (DayMetrics(blocks=2), []),
        # Escalado: con 10 turnos o más, 0 % o más del 50 %
        (DayMetrics(turns=10, escalated_turns=0), [("escalation_rate", "daily")]),
        (DayMetrics(turns=10, escalated_turns=6), [("escalation_rate", "daily")]),
        (DayMetrics(turns=10, escalated_turns=5), []),
        (DayMetrics(turns=9, escalated_turns=0), []),
        # Tokens: urgente con 3 veces la media de la semana (10.000 al día)
        (DayMetrics(tokens=30_000), [("tokens", "urgent")]),
        (DayMetrics(tokens=29_999), []),
    ],
)
def test_each_alert_fires_with_its_severity(today: DayMetrics, expected: list[tuple[str, str]]) -> None:
    # Los casos con 10 turnos o más llevan algún escalado, para que solo salte la señal que prueban
    assert [(a.signal, a.severity) for a in alerts(today, WEEK, THRESHOLDS)] == expected


def test_spikes_need_a_week_to_compare_with() -> None:
    # Sin historia (la API acaba de arrancar), «3 veces la media» no dice nada: solo cuenta el mínimo de bloqueos
    assert alerts(DayMetrics(tokens=5_000, blocks=2), [DayMetrics()] * 7, THRESHOLDS) == []


def test_no_events_no_alerts(client: TestClient) -> None:
    response = client.get("/alerts")

    assert response.status_code == 200
    assert response.json() == {"alerts": []}


def _write(metrics_cls: type[BaseMetrics], latency_ms: float = 10.0, **fields: object) -> None:
    """Escribe un evento como lo dejaría su span, con la duración que pide el test."""
    start = datetime.now(UTC)
    base = {
        "span_id": uuid4().hex,
        "started_at": start,
        "ended_at": start + timedelta(milliseconds=latency_ms),
        "latency_ms": latency_ms,
        "status": "ok",
    }
    write_event(Event.from_metrics(metrics_cls.model_validate(base | fields), environment="test"))


def _turn(seconds: float, cold_start: bool = False) -> None:
    """Un turno respondido: su evento `api` y, si arrancó en frío, la llamada al modelo que cargó el modelo."""
    trace_id = uuid4().hex
    _write(
        ApiMetrics,
        trace_id=trace_id,
        component=Component.api,
        name="api.post_message",
        latency_ms=seconds * 1000,
        endpoint="/sessions/{session_id}/messages",
        http_method="POST",
        status_code=200,
        request_bytes=50,
        response_bytes=500,
        session_id="s-001",
        escalated=True,  # para que la tasa de escalado no salte por el 0 %
    )
    if cold_start:
        _write(
            LlmCallMetrics,
            trace_id=trace_id,
            component=Component.agent,
            name="llm.agent",
            provider=LlmProvider.ollama,
            model="qwen3:4b-instruct",
            purpose=LlmPurpose.route_tool,
            temperature=0.0,
            max_tokens=1024,
            structured_output=False,
            input_tokens=10,
            output_tokens=5,
            finish_reason=FinishReason.stop,
            ollama=OllamaTimings(load_duration=60_000_000_000),  # 60 s cargando el modelo
        )


def test_cold_start_does_not_count_for_latency(client: TestClient) -> None:
    for _ in range(10):
        _turn(20.0)
    _turn(90.0, cold_start=True)

    signals = [a["signal"] for a in client.get("/alerts").json()["alerts"]]

    assert "latency_p95" not in signals


def test_ollama_down_raises_urgent_availability_alert(
    client: TestClient, agent_error: Callable[[str, str], None]
) -> None:
    agent_error("ollama_unavailable", "ollama")
    client.post("/sessions/s-001/messages", headers={"X-Client-Id": "C-001"}, json={"message": "Hola"})

    response = client.get("/alerts")

    assert {"signal": "availability", "severity": "urgent"}.items() <= response.json()["alerts"][0].items()
