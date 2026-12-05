"""El índice cargado en memoria (TRAVEL-019): los vectores de FAISS, la ficha de cada fragmento y el BM25.

Como `Buscador.__init__` de `12_buscar.py` del tema 7 S2: se carga una vez y sirve para muchas búsquedas.
"""

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import faiss

from contracts.errors import ComponentError
from rag.indexing.index import CHUNKS_FILE, INDEX_FILE, INFO_FILE
from rag.retrieval.lexical import Bm25, build_bm25


@dataclass(frozen=True, slots=True)
class Store:
    """Todo lo que hace falta para buscar. Las tres piezas van en el mismo orden: la posición i de FAISS, de `chunks`
    y de `bm25` es el mismo fragmento."""

    faiss_index: Any  # faiss.IndexFlatIP con un vector por fragmento (faiss no trae tipos)
    chunks: list[dict[str, Any]]  # la ficha de cada fragmento, tal como está en `chunks.jsonl`
    bm25: Bm25  # las estadísticas de palabras de sus `indexed_text`
    fingerprint: str  # la huella del índice (de `info.json`), para `versions.index_version` del span

    def positions_for_audience(self, audience: str | None) -> list[int] | None:
        """Las posiciones de los fragmentos de ese público («cliente» o «interno»). Sin público, None: no se filtra."""
        if audience is None:
            return None
        return [position for position, chunk in enumerate(self.chunks) if chunk.get("audience") == audience]


@lru_cache(maxsize=4)
def _read_store(index_dir: Path, info_modified_ns: int) -> Store:
    """Lee el índice de disco. `info_modified_ns` solo sirve de clave de la caché: si se recrea el índice, cambia."""
    lines = (index_dir / CHUNKS_FILE).read_text(encoding="utf-8").splitlines()
    chunks = [json.loads(line) for line in lines]
    faiss_index = faiss.read_index(str(index_dir / INDEX_FILE))
    fingerprint = json.loads((index_dir / INFO_FILE).read_text(encoding="utf-8"))["fingerprint"]
    return Store(faiss_index, chunks, build_bm25([chunk["indexed_text"] for chunk in chunks]), fingerprint)


def load_store(index_dir: Path) -> Store:
    """El índice de `index_dir`, leído una sola vez: se vuelve a leer solo si se recrea (cambia la fecha de
    `info.json`, que `build_index` escribe el último). Si no hay índice, para y dice cómo crearlo (como
    `Buscador.__init__` de `12_buscar.py`, pero con el error del proyecto: el agente no debe cerrarse por esto)."""
    info_file = index_dir / INFO_FILE
    if not info_file.exists():
        raise ComponentError("index_missing", "rag", f"No hay índice en {index_dir}: créalo con python -m rag.indexing")
    info_modified_ns = info_file.stat().st_mtime_ns
    return _read_store(index_dir.resolve(), info_modified_ns)
