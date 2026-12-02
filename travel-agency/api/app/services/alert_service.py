"""Las alertas de hoy: lee los eventos del día y de los 7 anteriores y aplica `domain/alerts.py`."""

from datetime import UTC, date, datetime, timedelta

from app import config
from app.domain.alerts import Alert, DayMetrics, alerts, day_metrics
from contracts.metrics import Component
from telemetry import events_path, read_events

_COMPONENTS = (Component.api, Component.agent, Component.text2sql)


def _metrics_of(day: date) -> DayMetrics:
    return day_metrics([e.metrics for c in _COMPONENTS for e in read_events(events_path(c, day))])


def current_alerts() -> list[Alert]:
    today = datetime.now(UTC).date()
    previous_days = [_metrics_of(today - timedelta(days=n)) for n in range(1, 8)]
    return alerts(_metrics_of(today), previous_days, config.ALERT_THRESHOLDS)
