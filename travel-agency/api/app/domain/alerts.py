"""Alertas sobre los eventos del día, como `alertas(m, umbrales)` de
`09_evaluacion_fiabilidad_seguridad/03_evalucacion_control_fiabilidad_seguridad/Soluciones_sesion3/deber_base.py`
y `metricas(eventos)` de `codigo_ejercicios/sesion3/observabilidad.py` (tema 9 S3).

Con las tres correcciones de su `explicacion-09.md` §8.1 (desvío 10): cada alerta con su **gravedad** (urgente o
aviso diario, actividad «diseña las alertas» del §3), una **ventana de tiempo** (el día frente a la media diaria de
los 7 anteriores, en vez de todos los logs y un número fijo) y **sin el arranque en frío** en la latencia.
"""

from dataclasses import dataclass
from enum import StrEnum
from statistics import mean

from pydantic import BaseModel

from app.domain.rules import llm_tokens
from contracts.agent import AgentStatus
from contracts.metrics import AgentMetrics, ApiMetrics, BaseMetrics, LlmCallMetrics

# La ruta de los mensajes: la usan la ruta de `main.py` y aquí, para saber qué eventos son turnos
MESSAGES_ENDPOINT = "/sessions/{session_id}/messages"


class Severity(StrEnum):
    """Una alerta que salta cada día deja de leerse: solo lo urgente despierta a alguien."""

    urgent = "urgent"  # puede hacer daño ahora mismo
    daily = "daily"  # hay que mirarlo, sin despertar a nadie


class Alert(BaseModel):
    signal: str
    severity: Severity
    message: str


@dataclass(frozen=True, slots=True)
class DayMetrics:
    """Lo que se vigila de un día (las `metricas()` de clase)."""

    turns: int = 0  # mensajes atendidos (respondidos o con error técnico; sin los 4xx del cliente)
    latency_p95_s: float = 0.0  # sin los turnos con arranque en frío
    failed_turns: int = 0  # error técnico (5xx) o límite de pasos (`errores_tecnicos` de clase)
    ollama_unavailable: bool = False
    blocks: int = 0  # bloqueos de los guardarraíles (entrada, herramienta y salida)
    escalated_turns: int = 0
    tokens: int = 0  # llamadas al modelo del agente y de text2sql


def day_metrics(events: list[BaseMetrics]) -> DayMetrics:
    """Las métricas de un día a partir de sus eventos (API, agente y text2sql)."""
    cold = {m.trace_id for m in events if isinstance(m, LlmCallMetrics) and m.ollama and m.ollama.cold_start}
    step_limit = {
        m.trace_id
        for m in events
        if isinstance(m, AgentMetrics) and m.error_type == AgentStatus.recursion_limit_reached.value
    }
    turns = [
        m
        for m in events
        if isinstance(m, ApiMetrics)
        and m.endpoint == MESSAGES_ENDPOINT
        and (m.status_code == 200 or m.status_code >= 500)
    ]
    latencies = sorted(m.latency_ms / 1000 for m in turns if m.trace_id not in cold)
    return DayMetrics(
        turns=len(turns),
        # El p95 de `metricas()` de clase
        latency_p95_s=latencies[min(len(latencies) - 1, round(0.95 * (len(latencies) - 1)))] if latencies else 0.0,
        failed_turns=sum(m.status_code >= 500 or m.trace_id in step_limit for m in turns),
        ollama_unavailable=any(m.error_type == "ollama_unavailable" for m in turns),
        blocks=sum(m.input_blocks + m.tool_blocks + m.output_blocks for m in events if isinstance(m, AgentMetrics)),
        escalated_turns=sum(m.escalated for m in turns),
        tokens=llm_tokens(events),
    )


def alerts(today: DayMetrics, previous_days: list[DayMetrics], thresholds: dict[str, float]) -> list[Alert]:
    """Una alerta por cada condición que se cumple hoy (`alertas(m, umbrales)` de clase, con gravedad y ventana)."""
    found = []
    if today.latency_p95_s > thresholds["latency_p95_s"]:
        found.append(
            Alert(
                signal="latency_p95",
                severity=Severity.daily,
                message=f"Latencia p95 de {today.latency_p95_s:.1f} s (umbral {thresholds['latency_p95_s']} s)",
            )
        )
    if today.turns and (today.turns - today.failed_turns) / today.turns < thresholds["availability"]:
        found.append(
            Alert(
                signal="availability",
                severity=Severity.urgent if today.ollama_unavailable else Severity.daily,
                message=f"{today.failed_turns} turnos con error técnico o límite de pasos en {today.turns}"
                + (": Ollama no responde" if today.ollama_unavailable else ""),
            )
        )
    week_blocks = mean(d.blocks for d in previous_days) if previous_days else 0.0
    if today.blocks >= thresholds["blocks_min"] and today.blocks >= thresholds["spike_factor"] * week_blocks:
        found.append(
            Alert(
                signal="blocks",
                severity=Severity.urgent,
                message=f"{today.blocks} bloqueos de guardarraíles (media de la semana: {week_blocks:.1f}): "
                "revisa si hay un intento de ataque",
            )
        )
    if today.turns >= thresholds["escalation_min_turns"]:
        rate = today.escalated_turns / today.turns
        if rate == 0 or rate > thresholds["escalation_max_rate"]:
            found.append(
                Alert(
                    signal="escalation_rate",
                    severity=Severity.daily,
                    message=f"Tasa de escalado del {rate:.0%} en {today.turns} turnos "
                    f"(ni 0 % ni más del {thresholds['escalation_max_rate']:.0%})",
                )
            )
    # Sin historia (la API acaba de arrancar) no hay media con la que comparar
    week_tokens = mean(d.tokens for d in previous_days) if previous_days else 0.0
    if week_tokens > 0 and today.tokens >= thresholds["spike_factor"] * week_tokens:
        found.append(
            Alert(
                signal="tokens",
                severity=Severity.urgent,
                message=f"{today.tokens} tokens hoy, {today.tokens / week_tokens:.1f} veces la media de la semana: "
                "¿hay una explicación? (LLM10)",
            )
        )
    return found
