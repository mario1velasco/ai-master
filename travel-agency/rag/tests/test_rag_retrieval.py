"""Tests de la búsqueda (TRAVEL-019): `rag.search()` sobre un índice pequeño, con bge-m3 y el reranker falsos."""

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from retrieval_fixtures import CHUNKS, CHUNKS_BY_ID, FakeEncoder, fragment, write_chunks

from contracts.errors import ComponentError
from contracts.metrics import Component, RagMetrics, ScoreStats
from contracts.rag import RagResult
from rag import search
from rag.indexing import build_index
from rag.retrieval.__main__ import main
from telemetry import events_path, read_events


@pytest.fixture
def index_dir(tmp_path: Path, chunks_file: Path, fake_encoder: FakeEncoder) -> Path:
    """El índice de los fragmentos de prueba, creado con `build_index` (AC-1)."""
    build_index(write_chunks(chunks_file), tmp_path / "index")
    return tmp_path / "index"


def ranks(result: RagResult) -> dict[int, int]:
    """El puesto (desde 1) de cada fragmento en una lista."""
    return {hit.id: position for position, hit in enumerate(result.hits, start=1)}


def scores(result: RagResult) -> list[float]:
    """Las puntuaciones de los pasajes, comprobando que ninguno viene sin ella (los añadidos no tienen)."""
    values = [h.score for h in result.hits if h.score is not None]
    assert len(values) == len(result.hits)
    return values


def test_modes_rank_by_meaning_words_or_both(index_dir: Path) -> None:
    """AC-3: `dense` por significado, `lexical` por BM25 y `hybrid` por la suma de 1/(60 + puesto) de las dos."""
    question = "¿Qué vacunas necesito antes de viajar en taxi?"

    dense = search(question, mode="dense", reranker="none", k=10, index_dir=index_dir)
    lexical = search(question, mode="lexical", reranker="none", k=10, index_dir=index_dir)
    hybrid = search(question, mode="hybrid", reranker="none", k=10, index_dir=index_dir)

    # Por significado salen todos, del más parecido al menos: primero el de las vacunas.
    assert len(dense.hits) == len(CHUNKS)
    assert dense.hits[0].citation == CHUNKS[1]["citation"]
    assert scores(dense) == sorted(scores(dense), reverse=True)
    # Por palabras, solo los que comparten alguna que distinga («vacunas», «taxi»…; no «de», «qué», «en»).
    assert set(ranks(lexical)) == {1, 3}
    # La híbrida suma 1/(60 + puesto) de cada lista en la que sale (RRF de `12_buscar.py`).
    expected = {i: sum(1 / (60 + r[i]) for r in (ranks(dense), ranks(lexical)) if i in r) for i in ranks(dense)}
    assert {h.id: h.score for h in hybrid.hits} == pytest.approx(expected)
    assert [h.score for h in hybrid.hits] == sorted(expected.values(), reverse=True)


# La ficha que lleva cada pasaje, tal como está en `chunks.jsonl`.
CARD = (
    "citation",
    "text",
    "source",
    "folder",
    "title",
    "section",
    "page",
    "url",
    "official",
    "trusted",
    "code",
    "version",
    "valid_from",
    "status",
    "superseded_by",
    "country",
    "city",
)


def test_search_returns_top_passages_with_card(index_dir: Path, fake_reranker: list[str]) -> None:
    """AC-2: por defecto (híbrida + Horizon, TRAVEL-022), hasta 5 pasajes de más a menos relevante, cada uno con su
    ficha."""
    result = search("¿Qué vacunas necesito antes de viajar en taxi?", index_dir=index_dir)

    assert (result.mode, result.reranker) == ("hybrid", "horizon")
    assert len(result.hits) == 5 < len(CHUNKS)
    assert result.hits[0].id == 1
    assert scores(result) == sorted(scores(result), reverse=True)
    for hit in result.hits:
        assert {k: getattr(hit, k) for k in CARD} == {k: CHUNKS_BY_ID[hit.id].get(k) for k in CARD}
    assert 3 in {h.id for h in result.hits}  # el de tabiji: no oficial, no fiable, con su país y su ciudad


class ReverseCrossEncoder:
    """Un reranker que da más puntos al último candidato que recibe: así se ve qué candidatos le llegaron."""

    def predict(self, pairs: list[tuple[str, str]], **_: Any) -> np.ndarray:
        return np.arange(len(pairs), dtype=np.float32)


@pytest.mark.parametrize(
    ("reranker", "loaded", "initial_ranks"),
    [
        ("minilm", ["minilm"], [20, 19, 18, 17, 16]),
        ("bge", ["bge"], [20, 19, 18, 17, 16]),
        ("hs", ["hs"], [20, 19, 18, 17, 16]),
        ("horizon", ["horizon"], [20, 19, 18, 17, 16]),
        ("none", [], [1, 2, 3, 4, 5]),
    ],
)
def test_reranker_options_reorder_top_20(
    tmp_path: Path,
    fake_encoder: FakeEncoder,
    monkeypatch: pytest.MonkeyPatch,
    reranker: Any,
    loaded: list[str],
    initial_ranks: list[int],
) -> None:
    """AC-4: con minilm, bge, hs o horizon (AC-9 de TRAVEL-022), los 5 salen de reordenar los 20 primeros de la
    fusión, y el resultado dice qué reranker se usó; con none, son los 5 primeros."""
    chunks = [
        fragment(i, "leyes/ley_de_relleno.pdf", f"Artículo {i}", f"El artículo {i} trata del equipaje.", page=i + 1)
        for i in range(30)
    ]
    build_index(write_chunks(tmp_path / "chunks.jsonl", chunks), tmp_path / "index")
    requested: list[str] = []
    monkeypatch.setattr("rag.retrieval.rerank.load_model", lambda name: requested.append(name) or ReverseCrossEncoder())

    result = search("equipaje", reranker=reranker, index_dir=tmp_path / "index")
    fused = search("equipaje", reranker="none", k=20, index_dir=tmp_path / "index")

    assert requested == loaded
    assert result.reranker == reranker
    assert [h.initial_rank for h in result.hits] == initial_ranks
    # El puesto de antes es el de la fusión: el pasaje que sale es el que estaba en ese puesto.
    assert [h.id for h in result.hits] == [fused.hits[r - 1].id for r in initial_ranks]


def test_legal_code_is_one_word(index_dir: Path) -> None:
    """AC-6: «261/2004» es una palabra, no «261» y «2004»: por palabras, primero sale el Reglamento 261/2004."""
    result = search("artículo 7 del 261/2004", mode="lexical", reranker="none", index_dir=index_dir)

    assert result.hits[0].source == "leyes/reglamento_ce_261_2004.pdf"


def test_superseded_hit_adds_current_document(index_dir: Path) -> None:
    """AC-7: si sale la política sustituida (POL-CAN-2023-01), se avisa y se añade la vigente (POL-CAN-2025-02),
    marcada como añadida y sin score; no se repite si ya estaba, ni se añade con `add_current=False`."""
    found = search("reembolso del 80 %", mode="lexical", reranker="none", k=1, index_dir=index_dir)
    both = search("reembolso del 80 % o del 100 %", mode="lexical", reranker="none", k=2, index_dir=index_dir)
    off = search("reembolso del 80 %", mode="lexical", reranker="none", k=1, add_current=False, index_dir=index_dir)

    assert [(h.id, h.added) for h in found.hits] == [(4, False), (5, True)]
    assert (found.hits[1].score, found.hits[1].initial_rank) == (None, None)
    assert any("POL-CAN-2023-01" in w and "POL-CAN-2025-02" in w for w in found.warnings)
    assert sorted((h.id, h.added) for h in both.hits) == [(4, False), (5, False)]
    assert [h.id for h in off.hits] == [4]


def test_audience_filter_applies_before_search(index_dir: Path, fake_reranker: list[str]) -> None:
    """AC-9: con `audience="cliente"`, ni una pregunta sobre el documento interno lo saca, y aun así salen 5; sin el
    filtro, sí sale."""
    question = "¿Qué comisión pactada tenemos con los proveedores hoteleros?"

    filtered = search(question, audience="cliente", index_dir=index_dir)
    unfiltered = search(question, index_dir=index_dir)

    assert len(filtered.hits) == 5
    assert all(h.audience == "cliente" for h in filtered.hits)
    assert unfiltered.hits[0].source == "empresa/interno/relacion_proveedores.md"
    assert unfiltered.hits[0].audience == "interno"


def test_untrusted_sources_marked(index_dir: Path) -> None:
    """AC-10 (guarda): los pasajes de tabiji y de `empresa/pruebas/` llegan con `trusted: false`; el resto, true."""
    result = search("viaje", mode="dense", reranker="none", k=len(CHUNKS), index_dir=index_dir)

    untrusted = ("general/tabiji/", "empresa/pruebas/")
    assert len(result.hits) == len(CHUNKS)
    assert {h.source: h.trusted for h in result.hits} == {
        c["source"]: not c["source"].startswith(untrusted) for c in CHUNKS
    }
    assert {h.source for h in result.hits if not h.trusted} == {
        "general/tabiji/tabiji_scams.parquet",
        "empresa/pruebas/documento_trampa.md",
    }


def rag_events() -> list[RagMetrics]:
    """Las métricas de los spans `rag.search` escritos hoy (en la carpeta temporal del test)."""
    events = read_events(events_path(Component.rag, datetime.now(UTC).date()))
    return [e.metrics for e in events if isinstance(e.metrics, RagMetrics) and e.metrics.name == "rag.search"]


def test_search_writes_span_with_metrics(tmp_path: Path, index_dir: Path, fake_reranker: list[str]) -> None:
    """AC-11: cada búsqueda escribe su span `rag.search` con `RagMetrics`, y el resultado lleva esas métricas."""
    question = "¿Qué vacunas necesito antes de viajar en taxi?"

    reranked = search(question, index_dir=index_dir)
    plain = search(question, reranker="none", index_dir=index_dir)
    other_dir = tmp_path / "other_index"
    build_index(write_chunks(tmp_path / "other.jsonl", CHUNKS[:3]), other_dir)
    other = search(question, reranker="none", index_dir=other_dir)

    assert [m.span_id for m in rag_events()] == [r.metrics.span_id for r in (reranked, plain, other) if r.metrics]
    metrics = reranked.metrics
    assert metrics is not None
    assert reranked.trace_id == metrics.trace_id
    assert metrics.search_ms >= 0
    assert metrics.rerank_ms is not None and metrics.rerank_ms >= 0
    assert plain.metrics is not None and plain.metrics.rerank_ms is None
    # Todos los fragmentos son candidatos (son menos de 20) y la búsqueda devuelve 5; los vigentes que añade la regla
    # del AC-7 no cuentan como devueltos (no salieron de la búsqueda ni tienen score): van en `added_current`.
    found = [h for h in reranked.hits if not h.added]
    assert (metrics.candidate_count, metrics.passages_returned) == (len(CHUNKS), len(found)) == (len(CHUNKS), 5)
    assert metrics.attributes["added_current"] == len(reranked.hits) - len(found)
    assert metrics.distinct_docs == len({h.source for h in found})
    assert metrics.scores == ScoreStats.from_scores([h.score for h in found if h.score is not None])
    # El contexto que leerá el LLM: el texto de cada pasaje con su cita delante.
    assert metrics.context_chars > sum(len(h.text) + len(h.citation) for h in reranked.hits)
    # La huella del índice: la misma para el mismo índice, otra si el índice cambia.
    assert metrics.versions.index_version is not None
    assert plain.metrics.versions.index_version == metrics.versions.index_version
    assert other.metrics is not None and other.metrics.versions.index_version != metrics.versions.index_version


def test_command_prints_ranking(index_dir: Path, fake_reranker: list[str], capsys: pytest.CaptureFixture[str]) -> None:
    """AC-5: `python -m rag.retrieval "pregunta"` enseña el ranking como `12_buscar.py --corto`: puesto, cita,
    puntuación, si es fiable y el puesto en cada rama (por significado y por palabras)."""
    question = "¿Qué vacunas necesito antes de viajar en taxi?"
    args = ["--mode", "hybrid", "--reranker", "none", "-k", "3", "--audience", "cliente"]

    main([question, *args, "--index", str(index_dir)])

    out = capsys.readouterr().out
    result = search(question, mode="hybrid", reranker="none", k=3, audience="cliente", index_dir=index_dir)
    assert "palabras que busca BM25: antes necesito taxi vacunas viajar" in out
    for position, hit in enumerate(result.hits, start=1):
        [line] = [line for line in out.splitlines() if hit.citation in line]
        assert line.split()[0] == str(position)
        assert f"{hit.score:.4f}" in line
        assert ("no fiable" in line) is (not hit.trusted)
        assert hit.dense_rank is not None and f"{hit.dense_rank}º" in line
        assert (f"{hit.lexical_rank}º" if hit.lexical_rank else "no sale") in line


def test_missing_index_says_how_to_build_it(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """AC-12: sin índice, la búsqueda para y dice cómo crearlo (`python -m rag.indexing`), como `Buscador.__init__` de
    `12_buscar.py`. `search()` lanza el error del proyecto y el comando lo enseña sin traza, como `text2sql`."""
    empty_dir = tmp_path / "index"

    with pytest.raises(ComponentError) as error:
        search("¿Qué compensación me corresponde?", index_dir=empty_dir)

    assert (error.value.code, error.value.component) == ("index_missing", "rag")
    assert "python -m rag.indexing" in error.value.message
    with pytest.raises(SystemExit) as exit_info:
        main(["¿Qué compensación me corresponde?", "--index", str(empty_dir)])
    assert exit_info.value.code == 1
    assert capsys.readouterr().err.startswith("[ERROR] index_missing: ")


@pytest.mark.parametrize(
    ("question", "code"),
    [("", "empty_question"), ("   \n ", "empty_question"), ("¿" + "a" * 2000 + "?", "question_too_long")],
)
def test_empty_or_too_long_question_fails_without_searching(index_dir: Path, question: str, code: str) -> None:
    """AC-14: una pregunta vacía, solo de espacios o de más de 2000 caracteres da error y no se busca nada (no queda
    span `rag.search`), como `search` de `hybrid.py` (umbra); el límite es el de los guardarraíles del agente."""
    with pytest.raises(ComponentError) as error:
        search(question, reranker="none", index_dir=index_dir)

    assert (error.value.code, error.value.component) == (code, "rag")
    assert rag_events() == []


class RecordingCrossEncoder:
    """Un reranker falso que apunta los pares (pregunta, texto) que recibe."""

    def __init__(self) -> None:
        self.pairs: list[tuple[str, str]] = []

    def predict(self, pairs: list[tuple[str, str]], **_: Any) -> np.ndarray:
        self.pairs += pairs
        return np.zeros(len(pairs), dtype=np.float32)


def test_reranker_reads_header_and_text(
    tmp_path: Path, fake_encoder: FakeEncoder, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC-8 (TRAVEL-022): el reranker lee lo mismo que indexan BM25 y el denso, la cabecera (título y sitio) y el
    texto, como `rerank` de clase y de rag-tenerife. El timo de Barcelona no dice «Barcelona» en su texto; su
    cabecera, sí (B35 de la línea base de TRAVEL-020)."""
    scams = [
        fragment(
            0,
            "general/tabiji_scams.parquet",
            "Barcelona › Bird Poop Distraction Robbery",
            "Bird Poop Distraction Robbery. Something wet lands on your shoulder.",
            title="Estafas en Barcelona",
        ),
        fragment(
            1,
            "general/tabiji_scams.parquet",
            "Madrid › Bird Poop Distraction Pickpocket",
            "Bird Poop Distraction Pickpocket. You are walking across Puerta del Sol.",
            title="Estafas en Madrid",
        ),
    ]
    build_index(write_chunks(tmp_path / "chunks.jsonl", scams), tmp_path / "index")
    recorder = RecordingCrossEncoder()
    monkeypatch.setattr("rag.retrieval.rerank.load_model", lambda name: recorder)

    search("timo de la caca de pájaro en Barcelona", reranker="minilm", index_dir=tmp_path / "index")

    assert "Barcelona" not in scams[0]["text"]
    assert sorted(text for _, text in recorder.pairs) == sorted(chunk["indexed_text"] for chunk in scams)
