"""El reranker (TRAVEL-019): un cross-encoder lee cada par (pregunta, pasaje) junto y le da una nota.

Las dos ramas comparan la pregunta con cada fragmento por separado (vectores o palabras); el cross-encoder los lee
juntos, así que acierta más, pero es lento: por eso solo reordena los 20 primeros de la fusión. No puede recuperar un
pasaje que no esté entre ellos.

Como `rerank` de la solución del tema 5 (sesión 3) y de `Ejercicios/rag-tenerife/.../experimentos/rerank.py`:
`CrossEncoder.predict` sobre los pares y ordenar de mayor a menor. Configurable (desvío): mMiniLM por defecto (el de
clase, 1,8 s con 20 candidatos en CPU), bge-reranker-v2-m3 (el de `PROYECTO.md`, ~20–30 s) o ninguno; TRAVEL-020
decide con Hit@k.
"""

from functools import cache
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sentence_transformers import CrossEncoder

# El nombre corto de cada reranker (el de `rag.search(reranker=…)`) y su modelo en Hugging Face.
MODELS = {
    "minilm": "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1",
    "bge": "BAAI/bge-reranker-v2-m3",
}
# Candidatos de la fusión que se reordenan (`PROYECTO.md` §4: top-20 al reranker).
CANDIDATES = 20


@cache
def load_model(name: str) -> "CrossEncoder":
    """Carga el reranker una vez por proceso, en CPU (como `cargar_reranker` de rag-tenerife). sentence-transformers
    se importa aquí y no arriba: así importar `rag` no carga `torch`, y los tests lo sustituyen por un falso."""
    from sentence_transformers import CrossEncoder

    return CrossEncoder(MODELS[name], device="cpu")


def rerank(name: str, question: str, candidates: list[tuple[int, str]]) -> list[tuple[int, float]]:
    """Reordena los candidatos (posición del fragmento, texto) por la nota del reranker, de más a menos, y los devuelve
    como (posición, nota)."""
    notes = load_model(name).predict([(question, text) for _, text in candidates])
    scored = [(position, float(note)) for (position, _), note in zip(candidates, notes, strict=True)]
    return sorted(scored, key=lambda item: item[1], reverse=True)
