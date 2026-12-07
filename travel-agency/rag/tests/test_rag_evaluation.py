"""Tests de la evaluación de la búsqueda (TRAVEL-020): `python -m rag.evaluation` mide en qué puesto sale la fuente
esperada de cada pregunta, en cada etapa."""

from typing import Any

from retrieval_fixtures import CHUNKS_BY_ID, fragment

from contracts.rag import RagHit
from rag.evaluation.evaluate import rank_of
from rag.evaluation.measure import compute_metrics


def as_hit(chunk: dict[str, Any]) -> RagHit:
    """El pasaje que devolvería la búsqueda para un fragmento de la ficha."""
    card = {name: chunk[name] for name in RagHit.model_fields if name in chunk}
    return RagHit.model_validate(card | {"score": 1.0, "initial_rank": 1})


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
