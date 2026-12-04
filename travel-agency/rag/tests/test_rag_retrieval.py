"""Tests de la búsqueda (TRAVEL-019): `rag.search()` sobre un índice pequeño, con bge-m3 y el reranker falsos."""

from pathlib import Path

import pytest
from retrieval_fixtures import CHUNKS, FakeEncoder, write_chunks

from contracts.rag import RagResult
from rag import search
from rag.indexing import build_index


@pytest.fixture
def index_dir(tmp_path: Path, fake_encoder: FakeEncoder) -> Path:
    """El índice de los fragmentos de prueba, creado con `build_index` (AC-1)."""
    build_index(write_chunks(tmp_path / "chunks" / "chunks.jsonl"), tmp_path / "index")
    return tmp_path / "index"


def ranks(result: RagResult) -> dict[int, int]:
    """El puesto (desde 1) de cada fragmento en una lista."""
    return {hit.id: position for position, hit in enumerate(result.hits, start=1)}


def test_modes_rank_by_meaning_words_or_both(index_dir: Path) -> None:
    """AC-3: `dense` por significado, `lexical` por BM25 y `hybrid` por la suma de 1/(60 + puesto) de las dos."""
    question = "¿Qué vacunas necesito antes de viajar en taxi?"

    dense = search(question, mode="dense", reranker="none", k=10, index_dir=index_dir)
    lexical = search(question, mode="lexical", reranker="none", k=10, index_dir=index_dir)
    hybrid = search(question, mode="hybrid", reranker="none", k=10, index_dir=index_dir)

    # Por significado salen todos, del más parecido al menos: primero el de las vacunas.
    assert len(dense.hits) == len(CHUNKS)
    assert dense.hits[0].citation == CHUNKS[1]["citation"]
    assert [h.score for h in dense.hits] == sorted((h.score for h in dense.hits), reverse=True)
    # Por palabras, solo los que comparten alguna que distinga («vacunas», «taxi»…; no «de», «qué», «en»).
    assert set(ranks(lexical)) == {1, 3}
    # La híbrida suma 1/(60 + puesto) de cada lista en la que sale (RRF de `12_buscar.py`).
    expected = {i: sum(1 / (60 + r[i]) for r in (ranks(dense), ranks(lexical)) if i in r) for i in ranks(dense)}
    assert {h.id: h.score for h in hybrid.hits} == pytest.approx(expected)
    assert [h.score for h in hybrid.hits] == sorted(expected.values(), reverse=True)
