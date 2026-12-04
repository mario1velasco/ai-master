"""La fusión de las dos ramas (TRAVEL-019): Reciprocal Rank Fusion (RRF).

Como `hibrida` de `12_buscar.py` del tema 7 S2 y `reciprocal_rank_fusion` de la solución del tema 5 (sesión 3). Cada
fragmento suma 1/(60 + puesto) por cada lista en la que sale: cuenta el puesto, no la puntuación, así no se mezclan el
coseno (0 a 1) y los puntos de BM25 (sin tope). Un fragmento que sale arriba en las dos listas gana. Con el
`defaultdict(float)` del tema 5 (el `Counter` de `12_buscar.py` es de enteros para ty).
"""

from collections import defaultdict

# La constante de RRF (60 en clase y en el artículo original): cuanto más alta, menos pesa ser el primero.
RRF_K = 60


def reciprocal_rank_fusion(rankings: list[list[tuple[int, float]]], k: int) -> list[tuple[int, float]]:
    """Junta varias listas (posición del fragmento, puntuación) en una, y devuelve los `k` fragmentos con más
    puntos RRF, como (posición, puntos RRF), de más a menos."""
    rrf_scores: defaultdict[int, float] = defaultdict(float)
    for ranking in rankings:
        for rank, (position, _) in enumerate(ranking, start=1):
            rrf_scores[position] += 1 / (RRF_K + rank)
    return sorted(rrf_scores.items(), key=lambda item: item[1], reverse=True)[:k]
