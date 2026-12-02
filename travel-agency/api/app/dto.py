"""Esquemas de petición y respuesta de la API (Pydantic v2), como `app/dto.py` de triage.

No van en `contracts/`: solo los usa la API y nada importa `api`. Se apoyan en los tipos de `contracts/` sin copiarlos
(`PROYECTO.md` §7, «Contrato de respuesta»).
"""

from pydantic import BaseModel, ConfigDict, Field

from app.domain.alerts import Alert
from contracts.agent import AgentStatus, Source
from contracts.metrics import AgentMetrics, EscalationReason, Versions
from telemetry import Event


class MessageRequest(BaseModel):
    """Un mensaje del cliente al asistente."""

    model_config = ConfigDict(extra="forbid")

    message: str = Field(min_length=1, description="Lo que escribe el cliente.")


class MessageResponse(BaseModel):
    """La respuesta del turno: los campos del `AgentAnswer` que enseña el §7 más lo que decide la API."""

    session_id: str = Field(description="Sesión de la conversación.")
    answer: str = Field(description="Texto de la respuesta.")
    status: AgentStatus = Field(description="Estado final del turno del agente.")
    answered_without_data: bool = Field(description="True si la respuesta no se apoya en ninguna consulta.")
    sources: list[Source] = Field(description="Una por cada consulta que salió bien.")
    tools_used: list[str] = Field(description="Herramientas usadas en el turno.")
    escalate_to_human: bool = Field(description="True si el turno pasa a una persona del equipo (lo decide la API).")
    escalation_reason: EscalationReason | None = Field(default=None, description="Por qué se escala; null si no.")
    versions: Versions = Field(description="Versiones de lo que influyó en la respuesta.")
    trace_id: str = Field(description="Traza del turno: su detalle está en GET /sessions/{session_id}/trace.")
    metrics: AgentMetrics | None = Field(description="Métricas del turno del agente.")


class HealthResponse(BaseModel):
    """El estado de la API y de lo que necesita para contestar (`HealthResponse` de triage, más la base y Ollama)."""

    status: str = Field(description="«ok» si la API responde.")
    app_name: str
    app_version: str
    use_mock: bool = Field(description="True si contesta el agente simulado.")
    prompt_version: str = Field(description="Versión del prompt del agente.")
    rules_version: str = Field(description="Versión de las reglas de la API.")
    database: str = Field(description="«ok» o «error».")
    ollama: str = Field(description="«ok», «unavailable» o «mock».")


class TraceTurn(BaseModel):
    """Un turno de la sesión: su `trace_id` y sus eventos, ordenados por inicio."""

    trace_id: str
    events: list[Event] = Field(description="Eventos de telemetría del turno, con sus métricas (sin textos).")


class TraceResponse(BaseModel):
    """La traza de una sesión (`TraceResponse` de triage): un turno por mensaje respondido, en orden."""

    session_id: str
    turns: list[TraceTurn]


class AlertsResponse(BaseModel):
    """Las alertas de hoy: lista vacía si todo va bien."""

    alerts: list[Alert]
