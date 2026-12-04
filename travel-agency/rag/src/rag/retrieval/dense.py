"""La rama densa (TRAVEL-019): la pregunta a vector y FAISS `IndexFlatIP` compara con todos.

Como `semantica` de `12_buscar.py` del tema 7 S2. Desvío: FAISS (`index.search`, la guía de índices §9.1) en vez de
`list_cosine_similarity` en DuckDB; con vectores normalizados, el producto escalar es el coseno.
"""

from typing import Any

from rag.embeddings import embed


def dense_search(index: Any, question: str, k: int) -> list[tuple[int, float]]:
    """Las `k` posiciones más parecidas a la pregunta, con su coseno. Una sola búsqueda con el k mayor: la búsqueda
    exacta da el mismo orden al recortar (`ejecutar_pruebas_chunks` de rag-tenerife)."""
    scores, positions = index.search(embed([question]), k)
    # FAISS rellena con -1 si hay menos de `k` vectores.
    return [(int(p), float(s)) for p, s in zip(positions[0], scores[0], strict=True) if p >= 0]
