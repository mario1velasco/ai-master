"""La rama densa (TRAVEL-019): busca por significado. La pregunta pasa a vector y FAISS la compara con todos.

Como `semantica` de `12_buscar.py` del tema 7 S2. Desvío: FAISS (`index.search`, la guía de índices §9.1) en vez de
`list_cosine_similarity` en DuckDB. Con vectores normalizados, el producto escalar de `IndexFlatIP` es el coseno: 1 si
dicen lo mismo, menos cuanto más se alejan.
"""

from typing import Any

import faiss
import numpy as np

from rag.embeddings import embed


def dense_search(
    faiss_index: Any, question: str, k: int, allowed_positions: list[int] | None = None
) -> list[tuple[int, float]]:
    """Los `k` fragmentos más parecidos a la pregunta, como (posición, coseno), de más a menos.

    Una sola búsqueda con el k mayor: la búsqueda exacta da el mismo orden al recortar (`ejecutar_pruebas_chunks` de
    rag-tenerife). Con `allowed_positions`, FAISS compara solo con esos fragmentos: prefiltro exacto con
    `IDSelectorBatch` (la guía de índices §9.2).
    """
    search_params = selector = None
    if allowed_positions is not None:
        # `SearchParameters(sel=…)` de la guía, con `sel` asignado aparte (así lo declaran los tipos de faiss). El
        # selector se guarda en una variable: si no, Python puede liberarlo antes de que FAISS lo use.
        selector = faiss.IDSelectorBatch(np.array(allowed_positions, dtype=np.int64))
        search_params = faiss.SearchParameters()
        search_params.sel = selector
    question_vector = embed([question])
    similarities, positions = faiss_index.search(question_vector, k, params=search_params)
    # Una fila por pregunta (aquí, una). FAISS rellena con -1 si hay menos de `k` fragmentos (o de permitidos).
    return [
        (int(position), float(similarity))
        for position, similarity in zip(positions[0], similarities[0], strict=True)
        if position >= 0
    ]
