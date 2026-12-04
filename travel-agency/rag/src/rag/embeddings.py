"""bge-m3: textos → vectores normalizados (TRAVEL-019). Lo comparten el índice y la búsqueda.

Como `embeber()` de `11_indice.py` del tema 7 S2, pero con sentence-transformers en CPU (`PROYECTO.md` §5, la guía de
índices §9.1 y el tema 5) en vez de Ollama: así no se turna en la GPU con el Qwen. En CPU y normalizados, como
`crear_modelos()` de `Ejercicios/rag-tenerife/experimentos/chunks.py` («en CPU evita bloqueos con la GPU»).
"""

from functools import cache
from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    from sentence_transformers import SentenceTransformer

MODEL = "BAAI/bge-m3"
# Por lotes, como `lote=16` de `embeber()` de clase.
BATCH_SIZE = 16


@cache
def load_model() -> "SentenceTransformer":
    """Carga bge-m3 una vez por proceso, en CPU. sentence-transformers (y `torch`) se importan aquí y no arriba: así
    importar `rag` no los carga, y los tests los sustituyen por un falso."""
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(MODEL, device="cpu")


def embed(texts: list[str], progress: bool = False) -> np.ndarray:
    """Vectores de una lista de textos, normalizados (así el producto escalar de FAISS es el coseno, guía §9.1).
    bge-m3 no lleva prefijos (`PREFIJOS` de `11_indice.py`: `("", "")`)."""
    vectors = load_model().encode(
        texts, batch_size=BATCH_SIZE, normalize_embeddings=True, show_progress_bar=progress, convert_to_numpy=True
    )
    return np.asarray(vectors, dtype=np.float32)
