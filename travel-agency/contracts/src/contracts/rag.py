"""Resultado de `rag.search()` (TRAVEL-019): los pasajes que recibirá el agente cuando busca en los documentos.

Como `Evidence` y `SearchResult` de `07-RAG/src/umbra/domain/models.py` del tema 5, con pydantic como `SqlResult`. La
ficha de cada pasaje es la de `chunks.jsonl` (TRAVEL-017 y TRAVEL-018), con lo que usa `13_preguntar_documentos.py`
del tema 7 S2 para responder: cita, título, código, estado, fecha, sustitución, página o sección.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from contracts.metrics import RagMetrics

# Las opciones de la búsqueda, en un solo sitio: las usan `RagResult`, `rag.search()` y su comando.
Mode = Literal["dense", "lexical", "hybrid"]
Reranker = Literal["minilm", "bge", "hs", "horizon", "none"]


class RagHit(BaseModel):
    """Un pasaje devuelto por la búsqueda, con su ficha."""

    model_config = ConfigDict(extra="forbid")

    id: int = Field(ge=0, description="Id del fragmento en `chunks.jsonl`.")
    citation: str = Field(min_length=1, description="Cita del fragmento («documento · pág. N» o «… · sección»).")
    text: str = Field(description="Texto del pasaje.")
    score: float | None = Field(
        description="Puntuación con la que salió: del reranker, o RRF, coseno o BM25 sin él; null si se añadió."
    )
    initial_rank: int | None = Field(
        ge=1,
        description="Puesto antes del reranker, en la lista del modo (`posición_inicial` de rag-tenerife); sin "
        "reranker, su puesto final; null si se añadió.",
    )
    dense_rank: int | None = Field(
        default=None,
        ge=1,
        description="Puesto en la rama densa (por significado, top-50); null si no salió o no se buscó por ella.",
    )
    lexical_rank: int | None = Field(
        default=None,
        ge=1,
        description="Puesto en la rama léxica (BM25, top-50); null si no salió o no se buscó por ella.",
    )
    added: bool = Field(
        default=False,
        description="True si no salió de la búsqueda: se añadió por ser el documento vigente de uno sustituido "
        "(`anadido` de `12_buscar.py`).",
    )
    source: str = Field(min_length=1, description="Ruta del documento dentro del corpus (p. ej. `leyes/….pdf`).")
    folder: str = Field(description="Carpeta del corpus: leyes, salud, seguridad, empresa o general.")
    title: str = Field(description="Título del documento.")
    section: str | None = Field(default=None, description="Sección (ruta de títulos); null en los PDF por página.")
    page: int | None = Field(default=None, ge=1, description="Página del PDF; null en el resto.")
    last_page: int | None = Field(
        default=None,
        ge=1,
        description="Última página que abarca el pasaje (TRAVEL-022: las páginas no cortan); null fuera de los PDF.",
    )
    url: str | None = Field(default=None, description="URL de la fuente original, si la tiene.")
    official: bool = Field(description="True si es una fuente oficial (leyes, ministerios, EASA…).")
    trusted: bool = Field(description="False si es contenido de terceros no fiable (tabiji, `empresa/pruebas/`).")
    audience: str | None = Field(
        default=None, description="Público del documento: cliente o interno («Público:» de la cabecera de `empresa/`)."
    )
    code: str | None = Field(default=None, description="Código del documento de `empresa/` (p. ej. POL-CAN-2025-02).")
    version: str | None = Field(default=None, description="Versión del documento de `empresa/`.")
    valid_from: str | None = Field(default=None, description="Vigente desde (dd/mm/aaaa), en `empresa/`.")
    status: str | None = Field(default=None, description="Estado del documento de `empresa/`: vigente o sustituido.")
    superseded_by: str | None = Field(default=None, description="Código del documento que lo sustituye, si lo hay.")
    country: str | None = Field(default=None, description="País (tabiji), en español.")
    city: str | None = Field(default=None, description="Ciudad (estafas de tabiji), en español.")


class RagResult(BaseModel):
    """Respuesta de la búsqueda a una pregunta: los pasajes, de más a menos relevante."""

    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1, description="La pregunta buscada.")
    mode: Mode = Field(description="Cómo se buscó: significado, palabras o las dos.")
    reranker: Reranker = Field(description="Reranker con el que se reordenó, o none.")
    hits: list[RagHit] = Field(
        default_factory=list, description="Pasajes, de más a menos relevante; al final, los vigentes añadidos."
    )
    metrics: RagMetrics | None = Field(
        default=None, description="Métricas de su span `rag.search`; null solo si la telemetría no pudo registrarlas."
    )
    trace_id: str = Field(
        min_length=1, description="Traza de la búsqueda: con ella se encuentran sus eventos (como en `SqlResult`)."
    )
    warnings: list[str] = Field(
        default_factory=list, description="Avisos para quien lee los pasajes (p. ej. que salió uno sustituido)."
    )
