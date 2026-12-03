"""Métricas de la conversión del corpus a Markdown (fase 4, TRAVEL-015): un span por documento."""

from enum import StrEnum
from typing import Self

from pydantic import Field, model_validator

from contracts.metrics.base import BaseMetrics, check_or_fill


class ConversionMethod(StrEnum):
    """Cómo se pasó el documento a Markdown."""

    copy = "copy"  # Markdown propio (empresa/), copiado tal cual
    text = "text"  # capa de texto del PDF con PyMuPDF
    html = "html"  # el <main> de la página con MarkItDown
    paddleocr_vl = "paddleocr-vl"  # lectura guardada de PaddleOCR-VL (TRAVEL-016), «sin revisar»


class ConversionMetrics(BaseMetrics):
    """Métricas del span `conversion.document`, uno por documento del corpus.

    El resumen del lote es el span padre `conversion.corpus` (BaseMetrics con los recuentos en `attributes`).
    """

    file: str = Field(min_length=1, description="Ruta del original relativa a la carpeta del corpus.")
    format: str = Field(min_length=1, description="Formato del original: su extensión sin punto (pdf, html, md).")
    method: ConversionMethod = Field(description="Cómo se convirtió.")
    pages: int | None = Field(default=None, ge=0, description="Páginas del PDF; null si no es un PDF.")
    ms_per_page: float | None = Field(
        default=None, ge=0, description="latency_ms / pages (se calcula si no viene); null si no es un PDF."
    )
    tables: int = Field(default=0, ge=0, description="Tablas Markdown (bloques de filas «| … |») en la salida.")
    empty_pages: list[int] = Field(
        default_factory=list, description="Páginas con menos de 25 caracteres de texto (MIN_PAGE_CHARS de any-to-any)."
    )
    missing_words: int = Field(
        default=0, ge=0, description="Palabras que el segundo lector ve y no están en el Markdown (OMITIDO?)."
    )
    added_words: int = Field(
        default=0, ge=0, description="Palabras del Markdown que el segundo lector no ve (AÑADIDO?)."
    )
    warnings: list[str] = Field(default_factory=list, description="Avisos para la revisión, en castellano.")

    @model_validator(mode="after")
    def _check_pages(self) -> Self:
        if self.pages is None:
            if self.ms_per_page is not None or self.empty_pages:
                raise ValueError("sin pages no puede haber ms_per_page ni empty_pages")
            return self
        if any(not 1 <= page <= self.pages for page in self.empty_pages):
            raise ValueError("empty_pages debe estar entre 1 y pages")
        if self.pages:
            check_or_fill(self, "ms_per_page", round(self.latency_ms / self.pages, 3))
        return self
