"""El índice cargado (TRAVEL-019): los vectores de FAISS, la ficha de cada fragmento y las estadísticas del BM25.

Como `Buscador.__init__` de `12_buscar.py` del tema 7 S2: se carga una vez y sirve para muchas búsquedas.
"""

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import faiss

from rag.indexing.index import CHUNKS_FILE, INDEX_FILE, INFO_FILE
from rag.retrieval.lexical import Bm25, build_bm25


@dataclass(frozen=True, slots=True)
class Store:
    """El índice FAISS (la posición i es el fragmento i), sus fragmentos y el BM25 de sus `indexed_text`."""

    index: Any  # faiss.Index (sin tipos en faiss)
    chunks: list[dict[str, Any]]
    bm25: Bm25

    def allowed(self, audience: str | None) -> list[int] | None:
        """Las posiciones de los fragmentos de ese público (TRAVEL-019); sin público, todas (None: sin filtro)."""
        if audience is None:
            return None
        return [i for i, c in enumerate(self.chunks) if c.get("audience") == audience]


@lru_cache(maxsize=4)
def _load(index_dir: Path, _stamp: int) -> Store:
    chunks = [json.loads(line) for line in (index_dir / CHUNKS_FILE).read_text(encoding="utf-8").splitlines()]
    index = faiss.read_index(str(index_dir / INDEX_FILE))
    return Store(index, chunks, build_bm25([c["indexed_text"] for c in chunks]))


def load_store(index_dir: Path) -> Store:
    """Carga el índice una vez: se vuelve a leer solo si se recrea (cambia la fecha de `info.json`)."""
    return _load(index_dir.resolve(), (index_dir / INFO_FILE).stat().st_mtime_ns)
