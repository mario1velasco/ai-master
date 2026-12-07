"""Tests de la evaluación de la búsqueda (TRAVEL-020): `python -m rag.evaluation` mide en qué puesto sale la fuente
esperada de cada pregunta, en cada etapa."""

from typing import Any

from retrieval_fixtures import CHUNKS_BY_ID, fragment

from contracts.rag import RagHit
from rag.evaluation.evaluate import rank_of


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
