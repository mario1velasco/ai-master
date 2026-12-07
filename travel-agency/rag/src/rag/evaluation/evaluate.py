"""Corregir una búsqueda: ¿en qué puesto sale la fuente esperada?

Como `coincide` y `posicion` de `07_llm_open_source/clase_03/DropLab_sesion_3/practica/sesion_2/14_evaluar_rag.py`.
Desvío: en clase la ficha guarda solo el nombre del archivo (`fuente`); aquí `source` lleva la carpeta del corpus
(`leyes/….pdf`), así que se compara su nombre. En el índice no hay dos documentos con el mismo nombre.
"""

from pathlib import Path

from contracts.rag import RagHit


def matches(hit: RagHit, source: str) -> bool:
    """¿El pasaje es de la fuente esperada? `source` es «archivo» (cualquier parte) o «archivo#página» (solo esa)."""
    if "#" in source:
        file_name, page = source.split("#")
        return Path(hit.source).name == file_name and str(hit.page) == page
    return Path(hit.source).name == source


def rank_of(hits: list[RagHit], sources: list[str]) -> int | None:
    """El puesto (desde 1) del primer pasaje de alguna de las fuentes esperadas; None si no sale."""
    for rank, hit in enumerate(hits, start=1):
        if any(matches(hit, source) for source in sources):
            return rank
    return None
