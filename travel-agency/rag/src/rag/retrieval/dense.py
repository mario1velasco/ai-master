"""La rama densa (TRAVEL-019): la pregunta a vector y FAISS `IndexFlatIP` compara con todos.

Como `semantica` de `12_buscar.py` del tema 7 S2. Desvío: FAISS (`index.search`, la guía de índices §9.1) en vez de
`list_cosine_similarity` en DuckDB; con vectores normalizados, el producto escalar es el coseno.
"""

from typing import Any

import faiss
import numpy as np

from rag.embeddings import embed


def dense_search(index: Any, question: str, k: int, allowed: list[int] | None = None) -> list[tuple[int, float]]:
    """Las `k` posiciones más parecidas a la pregunta, con su coseno. Una sola búsqueda con el k mayor: la búsqueda
    exacta da el mismo orden al recortar (`ejecutar_pruebas_chunks` de rag-tenerife). Con `allowed`, compara solo con
    esas posiciones: prefiltro exacto con `IDSelectorBatch` (la guía de índices §9.2)."""
    params = selector = None
    if allowed is not None:
        # `SearchParameters(sel=…)` de la guía, con `sel` asignado aparte (así lo declaran los tipos de faiss). El
        # selector se guarda en una variable: si no, Python puede liberarlo antes de que FAISS lo use.
        selector = faiss.IDSelectorBatch(np.array(allowed, dtype=np.int64))
        params = faiss.SearchParameters()
        params.sel = selector
    scores, positions = index.search(embed([question]), k, params=params)
    # FAISS rellena con -1 si hay menos de `k` vectores (o de permitidos).
    return [(int(p), float(s)) for p, s in zip(positions[0], scores[0], strict=True) if p >= 0]
