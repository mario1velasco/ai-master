"""Medir la búsqueda en cada etapa y calcular sus métricas.

Como `evaluar_recuperacion` de `07_llm_open_source/clase_03/DropLab_sesion_3/practica/sesion_2/14_evaluar_rag.py`:
por cada etapa, cuántas preguntas tienen la fuente esperada entre los `k` primeros (`aciertos`) y el MRR (la media de
1/puesto, 0 si no sale). Desvío del ticket: también Hit@20, que dice si el reranker tenía la fuente entre sus
candidatos.
"""

from collections.abc import Iterable, Mapping
from typing import Any

from rag.retrieval.rerank import CANDIDATES
from rag.retrieval.search import TOP_K

# La etapa de la que salen los candidatos de los rerankers, y las etapas que los reordenan: su Hit@20 es el de ella.
CANDIDATES_STAGE = "hybrid"
RERANKED_STAGES = ("hybrid_minilm", "hybrid_bge")


def ranks_within(ranks: Iterable[int | None], top: int) -> list[int]:
    """Los puestos que caen entre los `top` primeros (None es que no salió)."""
    return [rank for rank in ranks if rank is not None and rank <= top]


def stage_metrics(
    stage: str, ranks: Mapping[str, int | None], candidate_ranks: Mapping[str, int | None] | None
) -> dict[str, Any]:
    """Las métricas de una etapa a partir del puesto de la fuente esperada en cada pregunta (`ranks`, id → puesto).

    `candidate_ranks` son los puestos entre los 20 candidatos de los que sale Hit@20: los de la propia etapa o, si
    tiene reranker, los del híbrido; None si no se midieron (Hit@20 queda en None).
    """
    question_count = len(ranks)
    hit_ranks = ranks_within(ranks.values(), TOP_K)
    return {
        "stage": stage,
        "hits_at_5": len(hit_ranks),
        "total": question_count,
        "mrr": round(sum(1 / rank for rank in hit_ranks) / question_count, 3),
        "hits_at_20": None if candidate_ranks is None else len(ranks_within(candidate_ranks.values(), CANDIDATES)),
    }


def compute_metrics(ranks_by_stage: Mapping[str, Mapping[str, int | None]]) -> list[dict[str, Any]]:
    """Las métricas de cada etapa medida (`filas` de `evaluar_recuperacion`), en el mismo orden."""
    return [
        stage_metrics(
            stage,
            ranks,
            ranks_by_stage.get(CANDIDATES_STAGE) if stage in RERANKED_STAGES else ranks,
        )
        for stage, ranks in ranks_by_stage.items()
    ]
