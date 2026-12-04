"""El reranker (TRAVEL-019): un cross-encoder lee cada par (pregunta, pasaje) y los reordena.

Como `rerank` de la solución del tema 5 (sesión 3) y de `Ejercicios/rag-tenerife/.../experimentos/rerank.py`:
`CrossEncoder.predict` sobre los pares y ordenar de mayor a menor. Solo reordena los candidatos que le llegan: no puede
recuperar un pasaje que no esté entre ellos. Configurable (desvío): mMiniLM por defecto (el de clase, 1,8 s con 20
candidatos en CPU), bge-reranker-v2-m3 (el de `PROYECTO.md`, ~20–30 s) o ninguno; TRAVEL-020 decide con Hit@k.
"""

from functools import cache
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sentence_transformers import CrossEncoder

MODELS = {
    "minilm": "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1",
    "bge": "BAAI/bge-reranker-v2-m3",
}
# Candidatos de la fusión que se reordenan (`PROYECTO.md` §4: top-20 al reranker).
CANDIDATES = 20


@cache
def load_model(name: str) -> "CrossEncoder":
    """Carga el reranker una vez por proceso, en CPU (como `cargar_reranker` de rag-tenerife)."""
    from sentence_transformers import CrossEncoder

    return CrossEncoder(MODELS[name], device="cpu")


def rerank(name: str, question: str, candidates: list[tuple[int, str]]) -> list[tuple[int, float]]:
    """Las posiciones de los candidatos (posición, texto) reordenadas por la puntuación del reranker."""
    scores = load_model(name).predict([(question, text) for _, text in candidates])
    reordered = [(i, float(s)) for (i, _), s in zip(candidates, scores, strict=True)]
    return sorted(reordered, key=lambda item: item[1], reverse=True)
