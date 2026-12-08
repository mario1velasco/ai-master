"""`rag.search()` (TRAVEL-019): la pregunta entra; salen los pasajes más relevantes, con su cita y su ficha.

Como `Buscador.buscar` de `12_buscar.py` del tema 7 S2: tres modos (`dense` por significado, `lexical` por palabras,
`hybrid` las dos con RRF) y, después, el reranker sobre los 20 primeros (`PROYECTO.md` §4). Y la regla de negocio de
clase, en el código: si sale un fragmento de un documento sustituido, se avisa y se añade el documento que lo sustituye.

Las funciones internas trabajan con «posiciones»: la posición i es el fragmento i del índice (FAISS, la ficha y el
BM25 van en el mismo orden). Solo al final se convierten en pasajes (`RagHit`).
"""

from dataclasses import dataclass, field
from pathlib import Path
from time import perf_counter
from typing import Any

from contracts.errors import ComponentError
from contracts.metrics import Component, RagMetrics, ScoreStats, Versions
from contracts.rag import Mode, RagHit, RagResult, Reranker
from rag.constants import INDEX_DIR
from rag.retrieval.dense import dense_search
from rag.retrieval.fusion import reciprocal_rank_fusion
from rag.retrieval.lexical import lexical_search
from rag.retrieval.rerank import CANDIDATES, rerank
from rag.retrieval.store import Store, load_store
from telemetry import span

# Pasajes que se devuelven (`K` de clase).
TOP_K = 5
# El reranker por defecto (TRAVEL-022): Horizon, 48 de 51 con el troceo 1500/200 (D15 de `resultados_analisis.md`).
DEFAULT_RERANKER: Reranker = "horizon"
# La pregunta más larga que se busca: la de `search` de `hybrid.py` (umbra) y `MAX_INPUT_CHARS` de los guardarraíles
# del agente. Constante propia porque rag no depende del agente (es al revés).
MAX_QUESTION_CHARS = 2000
# Candidatos de cada rama que entran en la fusión (`PROYECTO.md` §4; en clase, 20).
CANDIDATES_PER_BRANCH = 50


@dataclass(slots=True)
class Ranking:
    """Lo que sale de buscar en un modo: los fragmentos de mejor a peor y, para explicar por qué salen, su puesto en
    cada rama (como las columnas «puesto por significado» y «puesto por palabras» de `12_buscar.py`)."""

    ranked: list[tuple[int, float]]  # (posición, puntuación), de mejor a peor
    dense_ranks: dict[int, int] = field(default_factory=dict)  # posición → puesto en la rama densa
    lexical_ranks: dict[int, int] = field(default_factory=dict)  # posición → puesto en la rama léxica


def ranks_of(ranking: list[tuple[int, float]]) -> dict[int, int]:
    """El puesto (desde 1) de cada posición en una lista."""
    return {position: rank for rank, (position, _) in enumerate(ranking, start=1)}


def rank_chunks(store: Store, question: str, mode: Mode, k: int, allowed_positions: list[int] | None) -> Ranking:
    """Los `k` mejores fragmentos para la pregunta según el modo, de más a menos. Con `allowed_positions`, solo entre
    esos fragmentos."""
    if mode == "dense":
        by_meaning = dense_search(store.faiss_index, question, k, allowed_positions)
        return Ranking(by_meaning, dense_ranks=ranks_of(by_meaning))
    if mode == "lexical":
        by_words = lexical_search(store.bm25, question, k, allowed_positions)
        return Ranking(by_words, lexical_ranks=ranks_of(by_words))
    # Híbrida: las dos listas, cada una con sus 50 mejores, fusionadas por su puesto.
    by_meaning = dense_search(store.faiss_index, question, CANDIDATES_PER_BRANCH, allowed_positions)
    by_words = lexical_search(store.bm25, question, CANDIDATES_PER_BRANCH, allowed_positions)
    fused = reciprocal_rank_fusion([by_meaning, by_words], k)
    return Ranking(fused, dense_ranks=ranks_of(by_meaning), lexical_ranks=ranks_of(by_words))


def to_hit(chunk: dict[str, Any], **found: Any) -> RagHit:
    """El pasaje de un fragmento: de su ficha, los campos que tiene `RagHit`, más lo que pone la búsqueda (`found`:
    score, puestos, added); pydantic valida la ficha al leerla."""
    card = {name: chunk[name] for name in RagHit.model_fields if name in chunk}
    return RagHit.model_validate(card | found)


def add_current_documents(store: Store, hits: list[RagHit], allowed_positions: list[int] | None) -> list[RagHit]:
    """La regla de `buscar(…, vigentes=True)` de `12_buscar.py`: por cada pasaje de un documento sustituido, se añade
    al final el primer fragmento del documento que lo sustituye, si no está ya entre los pasajes (y, con el filtro de
    público, solo entre `allowed_positions`, las mismas de la búsqueda: el filtro vale también para lo que se añade)."""
    searchable_chunks = (
        store.chunks if allowed_positions is None else [store.chunks[position] for position in allowed_positions]
    )
    present_ids = {hit.id for hit in hits}
    added_hits = []
    for hit in hits:
        if not hit.superseded_by:
            continue
        current_chunks = [
            chunk
            for chunk in searchable_chunks
            if chunk.get("code") == hit.superseded_by and chunk["id"] not in present_ids
        ]
        for chunk in current_chunks[:1]:
            added_hits.append(to_hit(chunk, score=None, initial_rank=None, added=True))
            present_ids.add(chunk["id"])
    return hits + added_hits


def superseded_warnings(hits: list[RagHit], add_current: bool) -> list[str]:
    """El aviso de `main()` de `12_buscar.py` cuando sale un documento sustituido, uno por cada sustitución. Sale
    también sin `add_current` (con `--sin-vigentes` en clase), y entonces dice que no se ha añadido el vigente."""
    ending = "se añade el vigente." if add_current else "no se ha añadido el vigente."
    # Cada pareja (sustituido, el que lo sustituye) una sola vez, en el orden en que salen.
    substitutions = dict.fromkeys((hit.code, hit.superseded_by) for hit in hits if hit.superseded_by)
    return [
        f"Ha salido un documento sustituido: {old_code} lo sustituye {new_code}; {ending}"
        for old_code, new_code in substitutions
    ]


def elapsed_ms(started: float) -> float:
    """Milisegundos desde `started` (un `perf_counter()`), con 3 decimales como `latency_ms` de los spans."""
    return round((perf_counter() - started) * 1000, 3)


def build_context(hits: list[RagHit]) -> str:
    """El contexto que leerá el LLM: cada pasaje con su cita delante, separados por una línea en blanco
    (`construir_contexto` de `Ejercicios/rag-tenerife/.../utilidades.py`). Con él se mide `context_chars`."""
    return "\n\n".join(f"[{hit.citation}] (fragmento {hit.id})\n{hit.text}" for hit in hits)


def search_metrics(
    found_hits: list[RagHit], context: str, candidate_count: int, search_ms: float, rerank_ms: float | None
) -> dict:
    """Los campos de `RagMetrics` de una búsqueda. Cuentan los pasajes que salieron de la búsqueda (`found_hits`); los
    vigentes que añade la regla del documento sustituido no (no son candidatos ni tienen score), pero sí entran en el
    contexto."""
    return {
        "search_ms": search_ms,
        "rerank_ms": rerank_ms,
        "candidate_count": candidate_count,
        "passages_returned": len(found_hits),
        "scores": ScoreStats.from_scores([hit.score for hit in found_hits if hit.score is not None]),
        "distinct_docs": len({hit.source for hit in found_hits}),
        "context_chars": len(context),
    }


def validated_question(question: str) -> str:
    """La pregunta sin espacios alrededor; vacía o de más de `MAX_QUESTION_CHARS`, error antes de buscar (como
    `search` de `hybrid.py` de umbra, con el error del proyecto y un código por caso)."""
    question = question.strip()
    if not question:
        raise ComponentError("empty_question", "rag", "La pregunta está vacía.")
    if len(question) > MAX_QUESTION_CHARS:
        raise ComponentError("question_too_long", "rag", f"La pregunta tiene más de {MAX_QUESTION_CHARS} caracteres.")
    return question


def search(
    question: str,
    *,
    mode: Mode = "hybrid",
    reranker: Reranker = DEFAULT_RERANKER,
    k: int = TOP_K,
    add_current: bool = True,
    audience: str | None = None,
    index_dir: Path = INDEX_DIR,
) -> RagResult:
    """Los `k` pasajes más relevantes para la pregunta.

    Args:
        question: la pregunta; se le quitan los espacios de alrededor (vacía o de más de 2000 caracteres, error).
        mode: `dense` (significado), `lexical` (palabras, BM25) o `hybrid` (las dos, con RRF).
        reranker: `horizon` (por defecto, TRAVEL-022), `minilm`, `bge`, `hs` o `none`; si hay, reordena los 20
            primeros del modo, leyendo su cabecera y su texto.
        k: cuántos pasajes devolver.
        add_current: si sale un documento sustituido, añadir el vigente (`vigentes=True` de clase).
        audience: «cliente» para buscar solo entre lo que puede ver el cliente (prefiltro exacto); None, todo.
        index_dir: la carpeta del índice (la de `python -m rag.indexing`).
    """
    question = validated_question(question)
    store = load_store(index_dir)
    allowed_positions = store.positions_for_audience(audience)
    versions = Versions(index_version=store.fingerprint)
    with span(
        "rag.search", component=Component.rag, metrics_cls=RagMetrics, input_text=question, versions=versions
    ) as search_span:
        # 1. Buscar: los k mejores del modo o, con reranker, los 20 mejores reordenados por él.
        started = perf_counter()
        if reranker == "none":
            ranking = rank_chunks(store, question, mode, k, allowed_positions)
            final_ranking = ranking.ranked
            search_ms, rerank_ms = elapsed_ms(started), None
        else:
            ranking = rank_chunks(store, question, mode, CANDIDATES, allowed_positions)
            search_ms = elapsed_ms(started)
            # El reranker lee lo mismo que BM25 y el denso, cabecera + texto, como `rerank` de clase (TRAVEL-022).
            candidate_texts = [(position, store.chunks[position]["indexed_text"]) for position, _ in ranking.ranked]
            started = perf_counter()
            final_ranking = rerank(reranker, question, candidate_texts)[:k]
            rerank_ms = elapsed_ms(started)
        candidate_count = len(ranking.ranked)
        # Como `rerank` de rag-tenerife: el puesto de cada candidato antes de reordenar (sin reranker, el final).
        rank_before_rerank = ranks_of(ranking.ranked)

        # 2. Convertir las posiciones en pasajes con su ficha y sus puestos.
        hits = [
            to_hit(
                store.chunks[position],
                score=score,
                initial_rank=rank_before_rerank[position],
                dense_rank=ranking.dense_ranks.get(position),
                lexical_rank=ranking.lexical_ranks.get(position),
            )
            for position, score in final_ranking
        ]

        # 3. La regla del documento sustituido: avisar y, con `add_current`, añadir el vigente.
        found_hits = hits
        warnings = superseded_warnings(found_hits, add_current)
        if add_current:
            hits = add_current_documents(store, found_hits, allowed_positions)

        # 4. Las métricas del span (`PROYECTO.md` §8): se escriben al cerrarlo.
        context = build_context(hits)
        search_span.fields.update(search_metrics(found_hits, context, candidate_count, search_ms, rerank_ms))
        search_span.attributes["added_current"] = len(hits) - len(found_hits)
        search_span.output_text = context
    metrics = search_span.metrics if isinstance(search_span.metrics, RagMetrics) else None
    return RagResult(
        question=question,
        mode=mode,
        reranker=reranker,
        hits=hits,
        metrics=metrics,
        trace_id=search_span.trace_id,
        warnings=warnings,
    )
