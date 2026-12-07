"""Tests de la evaluación de la búsqueda (TRAVEL-020): `python -m rag.evaluation` mide en qué puesto sale la fuente
esperada de cada pregunta, en cada etapa."""

import json
import re
from pathlib import Path
from typing import Any

import pytest
from retrieval_fixtures import CHUNKS_BY_ID, FakeEncoder, fragment, write_chunks

from contracts.rag import RagHit
from rag.evaluation.__main__ import main
from rag.evaluation.evaluate import rank_of
from rag.evaluation.measure import STAGES, StageRun, compute_metrics, print_repeated_failures, search_stage
from rag.indexing import build_index


def as_hit(chunk: dict[str, Any]) -> RagHit:
    """El pasaje que devolvería la búsqueda para un fragmento de la ficha."""
    card = {name: chunk[name] for name in RagHit.model_fields if name in chunk}
    return RagHit.model_validate(card | {"score": 1.0, "initial_rank": 1})


# Un examen pequeño sobre el índice falso (`retrieval_fixtures.CHUNKS`), buscando solo lo del cliente. Puestos de su
# fuente esperada en cada etapa (BM25, denso, híbrido, + mMiniLM, + bge):
# R01 1, 1, 1, 1, 1; R02 1, 4, 1, 1, 1; R03 —, 6, 6, —, —.
EXAM = [
    {
        "id": "R01",
        "category": "sanidad",
        "question": "¿Qué vacunas necesito antes de viajar?",
        "sources": ["sanidad_la_salud_tambien_viaja_2025.pdf"],
    },
    {
        "id": "R02",
        "category": "leyes",
        "question": "¿Qué compensación por retraso del vuelo?",
        "sources": ["reglamento_ce_261_2004.pdf"],
    },
    # Una fuente que no responde a la pregunta: falla en todas las etapas
    {
        "id": "R03",
        "category": "empresa",
        "question": "¿Qué vacunas necesito antes de viajar?",
        "sources": ["documento_trampa.md"],
    },
]


@pytest.fixture
def evaluation_dir(
    tmp_path: Path, fake_encoder: FakeEncoder, fake_reranker: list[str], monkeypatch: pytest.MonkeyPatch
) -> Path:
    """El índice falso y la batería `EXAM`, en carpetas temporales que usa `python -m rag.evaluation`."""
    index_dir = tmp_path / "index"
    build_index(write_chunks(tmp_path / "chunks.jsonl"), index_dir)
    exams_dir = tmp_path / "exams"
    exams_dir.mkdir()
    (exams_dir / "battery.json").write_text(json.dumps(EXAM, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr("rag.evaluation.__main__.EXAMS_DIR", exams_dir)
    monkeypatch.setattr("rag.evaluation.__main__.INDEX_DIR", index_dir)
    return tmp_path


REGULATION_PAGE_5 = fragment(
    9,
    "leyes/reglamento_ce_261_2004.pdf",
    "Artículo 7",
    "Retraso de cuatro horas: compensación según la distancia.",
    page=5,
    citation="reglamento_ce_261_2004.pdf · pág. 5",
)


def test_hit_by_file_or_by_page() -> None:
    """AC-2: «archivo» acierta con cualquier sección de ese archivo; «archivo#página», solo con esa página (`coincide`
    y `posicion` de `14_evaluar_rag.py`). El puesto es el del primer pasaje que coincide, desde 1."""
    hits = [
        as_hit(CHUNKS_BY_ID[0]),  # 1.º reglamento, pág. 4
        as_hit(CHUNKS_BY_ID[4]),  # 2.º cancelacion_reembolsos_2023.md (la v1): otro archivo
        as_hit(CHUNKS_BY_ID[5]),  # 3.º cancelacion_reembolsos.md · Plazos
        as_hit(REGULATION_PAGE_5),  # 4.º reglamento, pág. 5
    ]

    assert rank_of(hits, ["cancelacion_reembolsos.md"]) == 3
    assert rank_of(hits, ["reglamento_ce_261_2004.pdf"]) == 1
    assert rank_of(hits, ["reglamento_ce_261_2004.pdf#5"]) == 4
    assert rank_of(hits[:3], ["reglamento_ce_261_2004.pdf#5"]) is None
    # Con varias fuentes, basta una: el puesto de la primera que sale
    assert rank_of(hits, ["reglamento_ce_261_2004.pdf#5", "cancelacion_reembolsos.md"]) == 3


def test_metrics_follow_class_formulas() -> None:
    """AC-3: con la fuente esperada 1.ª, 3.ª y 12.ª, Hit@5 = 2/3, MRR = (1 + 1/3 + 0) / 3 = 0,444 (`aciertos` y `mrr`
    de `evaluar_recuperacion`) y Hit@20 = 3/3. Una etapa con reranker reordena los 20 candidatos del híbrido: su
    Hit@20 es el del híbrido, aunque ella solo devuelva 5."""
    hybrid_ranks = {"R01": 1, "R02": 3, "R03": 12}
    reranked_ranks = {"R01": 1, "R02": None, "R03": None}

    metrics_by_stage = {
        stage_metrics["stage"]: stage_metrics
        for stage_metrics in compute_metrics({"hybrid": hybrid_ranks, "hybrid_bge": reranked_ranks})
    }

    assert metrics_by_stage["hybrid"] == {
        "stage": "hybrid",
        "hits_at_5": 2,
        "total": 3,
        "mrr": 0.444,
        "hits_at_20": 3,
    }
    assert metrics_by_stage["hybrid_bge"] == {
        "stage": "hybrid_bge",
        "hits_at_5": 1,
        "total": 3,
        "mrr": 0.333,
        "hits_at_20": 3,
    }


def test_battery_prints_one_row_per_stage(evaluation_dir: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """AC-1: una fila por etapa, como la tabla de `14_evaluar_rag.py`: aciertos en los 5 primeros, MRR, Hit@20, ms por
    pregunta y los ids que fallan. Mientras mide, una línea por pregunta con su puesto en cada etapa."""
    main([])

    out = capsys.readouterr().out
    assert "🧪 Examen «battery»: 3 preguntas × 5 etapas" in out
    assert "R03  BM25 — · denso 6º · híbrido 6º · híbrido + mMiniLM — · híbrido + bge —" in out
    expected_rows = [
        ("BM25", "2/3", "0.667", "2/3"),
        ("denso", "2/3", "0.417", "3/3"),
        ("híbrido", "2/3", "0.667", "3/3"),
        ("híbrido + mMiniLM", "2/3", "0.667", "3/3"),
        ("híbrido + bge", "2/3", "0.667", "3/3"),
    ]
    for label, hits_at_5, mrr, hits_at_20 in expected_rows:
        row = rf"^{re.escape(label)}\s+{hits_at_5}\s+{mrr}\s+{hits_at_20}\s+\d+\s+R03$"
        assert re.search(row, out, re.MULTILINE), f"falta la fila de {label}"


def test_repeated_failures_with_their_note(capsys: pytest.CaptureFixture[str]) -> None:
    """AC-1: debajo de la tabla, «Fallan en varias etapas»: cada pregunta que falla en más de una, con esas etapas («en
    las 5» si son todas) y una nota que sale de sus puestos en el híbrido (sus 20 candidatos) y en los rerankers."""
    ranks_by_question: dict[str, tuple[int | None, ...]] = {
        # (BM25, denso, híbrido, + mMiniLM, + bge)
        "R01": (1, 1, 1, 1, 1),  # acierta en todas: no sale
        "R04": (None, None, None, None, None),
        "R05": (1, 2, 3, None, None),
        "R06": (2, 8, 12, None, None),
        "R07": (None, None, 2, 1, 1),
        "R08": (None, 1, 1, 1, 1),  # falla en una sola: no sale
    }
    stage_names = ["bm25", "dense", "hybrid", "hybrid_minilm", "hybrid_bge"]
    runs = {
        stage_name: StageRun(ranks={question_id: ranks[i] for question_id, ranks in ranks_by_question.items()})
        for i, stage_name in enumerate(stage_names)
    }

    print_repeated_failures(runs)

    lines = capsys.readouterr().out.strip().splitlines()
    assert lines[0] == "Fallan en varias etapas:"
    assert [line.split()[0] for line in lines[1:]] == ["R04", "R05", "R06", "R07"]
    assert re.search(
        r"R04\s+en las 5\s+→ ni la búsqueda la encuentra: revisar el examen, el troceo o el índice$", lines[1]
    )
    assert re.search(
        r"R05\s+híbrido \+ mMiniLM, híbrido \+ bge\s+→ la búsqueda la encuentra; los rerankers la bajan$", lines[2]
    )
    assert re.search(
        r"R06\s+denso, híbrido, híbrido \+ mMiniLM, híbrido \+ bge\s+→ está en los 20 del híbrido; ningún reranker la"
        r" sube$",
        lines[3],
    )
    assert re.search(r"R07\s+BM25, denso$", lines[4])


def test_searches_like_the_agent(evaluation_dir: Path) -> None:
    """AC-6: se busca como lo hará el agente, solo entre lo que puede ver el cliente (nada de `empresa/interno/`) y sin
    añadir el vigente de un documento sustituido (`vigentes=False` de clase). La v1 sustituida no cuenta como acierto:
    el puesto es el de la política vigente."""
    question = "¿Cuánto me devuelven si cancelo con más de 30 días?"
    current_policy = ["cancelacion_reembolsos.md"]

    for stage in STAGES:
        hits = search_stage(question, stage, evaluation_dir / "index")

        sources = [hit.source for hit in hits]
        assert not [source for source in sources if source.startswith("empresa/interno/")], stage.name
        assert not [hit for hit in hits if hit.added], stage.name
        assert "empresa/politicas/cancelacion_reembolsos_2023.md" in sources, stage.name
        assert rank_of(hits, current_policy) == sources.index("empresa/politicas/cancelacion_reembolsos.md") + 1


def test_breakdown_by_category(evaluation_dir: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """AC-4: para cada etapa, cuántas preguntas de cada categoría tienen la fuente esperada entre los 5 primeros
    (`print_breakdown` del paquete `evaluation/`, como text2sql y el agente)."""
    main([])

    out = capsys.readouterr().out
    for label in ["BM25", "denso", "híbrido", "híbrido + mMiniLM", "híbrido + bge"]:
        assert (
            f"   Por categoría · {label}:\n"
            "   · sanidad     1/1 aciertos\n"
            "   · leyes       1/1 aciertos\n"
            "   · empresa     0/1 aciertos\n"
        ) in out, f"falta el desglose de {label}"
