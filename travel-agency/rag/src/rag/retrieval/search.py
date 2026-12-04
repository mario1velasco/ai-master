"""`rag.search()` (TRAVEL-019): la pregunta entra; salen los pasajes más relevantes, con su cita.

Como `Buscador.buscar` de `12_buscar.py` del tema 7 S2: tres modos (`dense` por significado, `lexical` por palabras,
`hybrid` las dos con RRF) y, después, el reranker sobre los 20 primeros (`PROYECTO.md` §4).
"""

from pathlib import Path
from typing import Any, Literal

from contracts.rag import RagHit, RagResult
from rag.retrieval.dense import dense_search
from rag.retrieval.fusion import reciprocal_rank_fusion
from rag.retrieval.lexical import lexical_search
from rag.retrieval.rerank import CANDIDATES, rerank
from rag.retrieval.store import Store, load_store

Mode = Literal["dense", "lexical", "hybrid"]
Reranker = Literal["minilm", "bge", "none"]

INDEX_DIR = Path(__file__).resolve().parents[3] / "index"
# Pasajes que se devuelven (`K` de clase).
K = 5
# Candidatos de cada rama (`PROYECTO.md` §4; en clase, 20).
CANDIDATES_PER_BRANCH = 50
# La ficha de `chunks.jsonl` que va en cada pasaje (`RagHit`).
CARD_FIELDS = tuple(f for f in RagHit.model_fields if f != "score")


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


def to_hit(chunk: dict[str, Any], score: float) -> RagHit:
    """El pasaje con la ficha de su fragmento (pydantic la valida al leerla de `chunks.jsonl`)."""
    return RagHit.model_validate({f: chunk.get(f) for f in CARD_FIELDS} | {"score": score})


def search(
    question: str,
    *,
    mode: Mode = "hybrid",
    reranker: Reranker = "minilm",
    k: int = K,
    index_dir: Path = INDEX_DIR,
) -> RagResult:
    """Los `k` pasajes más relevantes para la pregunta: los del modo, reordenados por el reranker si lo hay."""
    store = load_store(index_dir)
    if reranker == "none":
        ranked = rank(store, question, mode, k)
    else:
        candidates = rank(store, question, mode, CANDIDATES)
        ranked = rerank(reranker, question, [(i, store.chunks[i]["text"]) for i, _ in candidates])[:k]
    hits = [to_hit(store.chunks[i], s) for i, s in ranked]
    return RagResult(question=question, mode=mode, reranker=reranker, hits=hits)
