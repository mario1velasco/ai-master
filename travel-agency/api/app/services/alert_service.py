"""Las alertas de hoy: lee los eventos del día y de los 7 anteriores y aplica `domain/alerts.py`."""

from datetime import UTC, date, datetime, timedelta

from app import config
from app.domain.alerts import Alert, DayMetrics, alerts, day_metrics
from app.events import day_events


def _metrics_of(day: date) -> DayMetrics:
    return day_metrics([event.metrics for event in day_events(day)])


def current_alerts() -> list[Alert]:
    today = datetime.now(UTC).date()
    previous_days = [_metrics_of(today - timedelta(days=n)) for n in range(1, 8)]
    return alerts(_metrics_of(today), previous_days, config.ALERT_THRESHOLDS)
