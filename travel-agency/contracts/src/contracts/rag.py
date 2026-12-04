"""Resultado de `rag.search()` (TRAVEL-019): los pasajes que recibirá el agente cuando busca en los documentos.

Como `Evidence` y `SearchResult` de `07-RAG/src/umbra/domain/models.py` del tema 5, con pydantic como `SqlResult`.
"""

from pydantic import BaseModel, ConfigDict, Field


class RagHit(BaseModel):
    """Un pasaje devuelto por la búsqueda."""

    model_config = ConfigDict(extra="forbid")

    id: int = Field(ge=0, description="Id del fragmento en `chunks.jsonl`.")
    citation: str = Field(min_length=1, description="Cita del fragmento («documento · pág. N» o «… · sección»).")
    text: str = Field(description="Texto del pasaje.")
    score: float = Field(description="Puntuación con la que salió (coseno, BM25 o RRF, según el modo).")


class RagResult(BaseModel):
    """Respuesta de la búsqueda a una pregunta: los pasajes, de más a menos relevante."""

    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1, description="La pregunta buscada.")
    hits: list[RagHit] = Field(default_factory=list, description="Pasajes, de más a menos relevante.")
