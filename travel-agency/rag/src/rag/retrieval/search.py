"""`rag.search()` (TRAVEL-019): la pregunta entra; salen los pasajes más relevantes, con su cita.

Como `Buscador.buscar` de `12_buscar.py` del tema 7 S2: tres modos (`dense` por significado, `lexical` por palabras,
`hybrid` las dos con RRF) y, después, el reranker sobre los 20 primeros (`PROYECTO.md` §4). Y la regla de negocio de
clase, en el código: si sale un fragmento de un documento sustituido, se avisa y se añade el documento que lo sustituye.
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
CARD_FIELDS = tuple(f for f in RagHit.model_fields if f not in ("score", "initial_rank", "added"))


def rank(store: Store, question: str, mode: Mode, k: int, allowed: list[int] | None) -> list[tuple[int, float]]:
    """Las posiciones de los fragmentos con su puntuación, según el modo; con `allowed`, solo entre esas."""
    if mode == "dense":
        return dense_search(store.index, question, k, allowed)
    if mode == "lexical":
        return lexical_search(store.bm25, question, k, allowed)
    branches = [
        dense_search(store.index, question, CANDIDATES_PER_BRANCH, allowed),
        lexical_search(store.bm25, question, CANDIDATES_PER_BRANCH, allowed),
    ]
    return reciprocal_rank_fusion(branches, k)


def to_hit(chunk: dict[str, Any], score: float | None, initial_rank: int | None, added: bool = False) -> RagHit:
    """El pasaje con la ficha de su fragmento (pydantic la valida al leerla de `chunks.jsonl`)."""
    card = {f: chunk.get(f) for f in CARD_FIELDS}
    return RagHit.model_validate(card | {"score": score, "initial_rank": initial_rank, "added": added})


def add_current_documents(store: Store, hits: list[RagHit], audience: str | None) -> list[RagHit]:
    """La regla de `buscar(…, vigentes=True)` de `12_buscar.py`: por cada pasaje de un documento sustituido, se añade
    el primer fragmento del documento que lo sustituye que no esté ya entre los pasajes (y, con `audience`, de ese
    público: el filtro vale también para lo que se añade)."""
    ids = {h.id for h in hits}
    added = []
    for hit in hits:
        if not hit.superseded_by:
            continue
        current = [
            c
            for c in store.chunks
            if c.get("code") == hit.superseded_by
            and c["id"] not in ids
            and (audience is None or c.get("audience") == audience)
        ]
        for chunk in current[:1]:
            added.append(to_hit(chunk, None, None, added=True))
            ids.add(chunk["id"])
    return hits + added


def superseded_warnings(hits: list[RagHit], add_current: bool) -> list[str]:
    """El aviso de `main()` de `12_buscar.py` cuando sale un documento sustituido, uno por cada sustitución; sale
    también sin `add_current` (con `--sin-vigentes` en clase), y entonces dice que no se añade nada."""
    then = "se añade el vigente." if add_current else "no se ha añadido el vigente."
    pairs = dict.fromkeys((h.code, h.superseded_by) for h in hits if h.superseded_by)
    return [f"Ha salido un documento sustituido: {old} lo sustituye {new}; {then}" for old, new in pairs]


def search(
    question: str,
    *,
    mode: Mode = "hybrid",
    reranker: Reranker = "minilm",
    k: int = K,
    add_current: bool = True,
    audience: str | None = None,
    index_dir: Path = INDEX_DIR,
) -> RagResult:
    """Los `k` pasajes más relevantes para la pregunta: los del modo, reordenados por el reranker si lo hay. Con
    `add_current`, si sale un documento sustituido se añade el vigente (como `vigentes=True` de clase). Con
    `audience` («cliente»), solo se busca entre los fragmentos de ese público: prefiltro exacto, antes de buscar."""
    store = load_store(index_dir)
    allowed = store.allowed(audience)
    if reranker == "none":
        ranked = rank(store, question, mode, k, allowed)
        initial = {i: position for position, (i, _) in enumerate(ranked, start=1)}
    else:
        # Como `rerank` de rag-tenerife: se guarda el puesto de cada candidato antes de reordenar.
        candidates = rank(store, question, mode, CANDIDATES, allowed)
        initial = {i: position for position, (i, _) in enumerate(candidates, start=1)}
        ranked = rerank(reranker, question, [(i, store.chunks[i]["text"]) for i, _ in candidates])[:k]
    hits = [to_hit(store.chunks[i], s, initial[i]) for i, s in ranked]
    warnings = superseded_warnings(hits, add_current)
    if add_current:
        hits = add_current_documents(store, hits, audience)
    return RagResult(question=question, mode=mode, reranker=reranker, hits=hits, warnings=warnings)
