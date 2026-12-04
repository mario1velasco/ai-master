"""`rag.search()` (TRAVEL-019): la pregunta entra; salen los pasajes más relevantes, con su cita.

Como `Buscador.buscar` de `12_buscar.py` del tema 7 S2: tres modos (`dense` por significado, `lexical` por palabras,
`hybrid` las dos con RRF).
"""

from pathlib import Path
from typing import Literal

from contracts.rag import RagHit, RagResult
from rag.retrieval.dense import dense_search
from rag.retrieval.fusion import reciprocal_rank_fusion
from rag.retrieval.lexical import lexical_search
from rag.retrieval.store import Store, load_store

Mode = Literal["dense", "lexical", "hybrid"]
Reranker = Literal["minilm", "bge", "none"]

INDEX_DIR = Path(__file__).resolve().parents[3] / "index"
# Pasajes que se devuelven (`K` de clase).
K = 5
# Candidatos de cada rama (`PROYECTO.md` §4; en clase, 20).
CANDIDATES_PER_BRANCH = 50


def rank(store: Store, question: str, mode: Mode, k: int) -> list[tuple[int, float]]:
    """Las posiciones de los fragmentos con su puntuación, según el modo."""
    if mode == "dense":
        return dense_search(store.index, question, k)
    if mode == "lexical":
        return lexical_search(store.bm25, question, k)
    branches = [
        dense_search(store.index, question, CANDIDATES_PER_BRANCH),
        lexical_search(store.bm25, question, CANDIDATES_PER_BRANCH),
    ]
    return reciprocal_rank_fusion(branches, k)


def search(
    question: str,
    *,
    mode: Mode = "hybrid",
    reranker: Reranker = "none",
    k: int = K,
    index_dir: Path = INDEX_DIR,
) -> RagResult:
    """Los `k` pasajes más relevantes para la pregunta."""
    store = load_store(index_dir)
    hits = [
        RagHit(id=store.chunks[i]["id"], citation=store.chunks[i]["citation"], text=store.chunks[i]["text"], score=s)
        for i, s in rank(store, question, mode, k)
    ]
    return RagResult(question=question, hits=hits)
