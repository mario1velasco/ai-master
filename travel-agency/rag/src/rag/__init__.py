"""Corpus documental, conversión a Markdown y búsqueda híbrida."""

from rag.constants import INDEX_DIR
from rag.retrieval import search

__version__ = "0.1.0"

# `INDEX_DIR` (TRAVEL-021): la carpeta del índice por defecto, para quien busca desde fuera del paquete (el agente).
__all__ = ["INDEX_DIR", "search"]
