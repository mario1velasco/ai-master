"""La fusión de las dos ramas (TRAVEL-019): Reciprocal Rank Fusion.

Como `hibrida` de `12_buscar.py` del tema 7 S2 y `reciprocal_rank_fusion` de la solución del tema 5 (sesión 3): suma
1/(60 + puesto) de cada lista; cuenta el puesto, no la puntuación, así no mezcla escalas distintas. Con el
`defaultdict(float)` del tema 5 (el `Counter` de `12_buscar.py` es de enteros para ty).
"""

from collections import defaultdict

RRF_K = 60


def reciprocal_rank_fusion(rankings: list[list[tuple[int, float]]], k: int) -> list[tuple[int, float]]:
    """Las `k` posiciones con más puntos RRF."""
    points: defaultdict[int, float] = defaultdict(float)
    for ranking in rankings:
        for position, (i, _) in enumerate(ranking, start=1):
            points[i] += 1 / (RRF_K + position)
    return sorted(points.items(), key=lambda item: item[1], reverse=True)[:k]
