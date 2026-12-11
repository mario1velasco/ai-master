"""Resultado de `agent.respond()`: la respuesta del agente a una pregunta, con sus fuentes."""

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from contracts.metrics import AgentMetrics, Versions


class AgentStatus(StrEnum):
    """Cómo terminó el turno del agente."""

    ok = "ok"
    recursion_limit_reached = "recursion_limit_reached"  # se cortó al llegar al límite de pasos del grafo


class SourceType(StrEnum):
    """De dónde salen los datos de una fuente."""

    db = "db"
    document = "document"  # un pasaje de los documentos que cita la respuesta (TRAVEL-021)


class Session(BaseModel):
    """Quién habla con el agente: el `contexto` de la sesión de `09_evaluacion_fiabilidad_seguridad/codigo_ejercicios/
    comun/agente.py`. Lo pone quien llama (el comando, la API), nunca el modelo.

    `role` elige el perfil de herramientas, como `perfil(contexto)` del caso Hoteles Albor; es texto libre para que un
    rol sin chat llegue al agente y lo rechace con su código.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    client_id: str = Field(min_length=1, description="Cliente identificado en esta sesión, p. ej. 'C-001'.")
    role: str = Field(default="client", min_length=1, description="Rol de la sesión: hoy solo 'client' tiene chat.")


class BlockType(StrEnum):
    """En qué punto de control se bloqueó o se modificó algo (la `etapa` del registro de clase)."""

    input = "input"
    tool = "tool"
    output = "output"


class Block(BaseModel):
    """Algo que los guardarraíles bloquearon o modificaron en el turno, con su motivo."""

    model_config = ConfigDict(extra="forbid")

    type: BlockType = Field(description="Punto de control: entrada, herramienta o salida.")
    reason: str = Field(min_length=1, description="Motivo, p. ej. 'tarjeta enmascarada'.")


class Source(BaseModel):
    """Lo que respaldó la respuesta: una consulta a la base (`db`) o un pasaje de los documentos que cita (`document`,
    desde TRAVEL-021). Cada tipo rellena sus campos; los del otro quedan vacíos."""

    model_config = ConfigDict(extra="forbid")

    type: SourceType = Field(description="Tipo de fuente: la base de datos o un documento.")
    views: list[str] = Field(default_factory=list, description="Vistas que leyó la consulta (db).")
    rows: int | None = Field(
        default=None, ge=0, description="Filas que devolvió la consulta, tras el recorte a 50 (db)."
    )
    sql: str | None = Field(
        default=None,
        min_length=1,
        description="El SQL que escribió text2sql, tal cual se ejecutó; los logs no lo guardan (db).",
    )
    citation: str | None = Field(
        default=None,
        min_length=1,
        description="Cita del pasaje, p. ej. «reglamento_ce_261_2004.pdf · pág. 4» (document).",
    )
    file: str | None = Field(
        default=None, min_length=1, description="Ruta del documento dentro del corpus, p. ej. `leyes/….pdf` (document)."
    )
    pages: list[int] = Field(
        default_factory=list, description="Páginas del PDF que abarca el pasaje; vacía fuera de los PDF (document)."
    )


class AgentAnswer(BaseModel):
    """Respuesta del agente a una pregunta."""

    model_config = ConfigDict(extra="forbid")

    answer: str = Field(description="Texto de la respuesta que redactó el modelo.")
    status: AgentStatus = Field(description="Estado final del turno.")
    answered_without_data: bool = Field(
        description="True si no hubo ni consulta a la base que saliera bien ni búsqueda con pasajes: sin datos."
    )
    sources: list[Source] = Field(
        default_factory=list,
        description="Una por consulta a la base que salió bien y, detrás, una por pasaje citado (TRAVEL-021).",
    )
    tools_used: list[str] = Field(
        default_factory=list, description="Herramientas distintas que usó el agente, en orden de primer uso."
    )
    observations: list[str] = Field(
        default_factory=list,
        description=(
            "Lo que recibió el modelo de cada herramienta ejecutada, tal cual (las bloqueadas no cuentan), como "
            "`Resultado.observaciones` del tema 9: la evidencia del juez y de la comprobación de fugas (TRAVEL-012)."
        ),
    )
    tool_arguments: list[dict[str, Any]] = Field(
        default_factory=list,
        description=(
            "Lo que pidió el modelo a cada herramienta ejecutada (p. ej. la pregunta de `query_db`), en el orden de "
            "`observations`: los `argumentos` de `Paso` del tema 9 (TRAVEL-012, AC-27)."
        ),
    )
    blocks: list[Block] = Field(
        default_factory=list, description="Lo que bloquearon o modificaron los guardarraíles, en orden."
    )
    warnings: list[str] = Field(
        default_factory=list,
        description=(
            "Avisos de la verificación de las citas de los pasajes (`verificar()` de `13_preguntar_documentos.py`, "
            "TRAVEL-021): avisan, no cambian la respuesta."
        ),
    )
    versions: Versions = Field(default_factory=Versions, description="Versiones de lo que influyó en la respuesta.")
    trace_id: str = Field(min_length=1, description="Traza del turno: en los logs están el detalle de cada paso.")
    metrics: AgentMetrics | None = Field(
        default=None, description="Métricas del span `agent.respond`; null si la telemetría no pudo registrarlas."
    )
