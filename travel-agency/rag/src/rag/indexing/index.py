"""El índice (TRAVEL-019): cada fragmento de `chunks.jsonl` pasa a vector y se guarda en FAISS con su ficha al lado.

Como `cargar_corpus()` y `crear()` de `11_indice.py` del tema 7 S2. Desvío: los vectores van en un `IndexFlatIP` de
FAISS (búsqueda exacta, `PROYECTO.md` §4 y la guía de índices §9.1) y no en una tabla de DuckDB; FAISS solo guarda los
números, así que la ficha va al lado, en el mismo orden (la posición i de FAISS es el fragmento i), y los datos del
índice en `info.json` (la tabla `info` de clase).
"""

import json
import shutil
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import faiss

from contracts.metrics import short_hash
from rag.embeddings import MODEL, embed

# La carpeta del índice por defecto (`rag/index/`, fuera de git): la escribe `python -m rag.indexing` y la lee
# `rag.search()` (`ruta_indice` de clase, que también usan `crear` y `Buscador`).
INDEX_DIR = Path(__file__).resolve().parents[3] / "index"
INDEX_FILE = "index.faiss"
CHUNKS_FILE = "chunks.jsonl"
INFO_FILE = "info.json"


def read_chunks(chunks_file: Path) -> list[dict[str, Any]]:
    """Los fragmentos de un `chunks.jsonl`, uno por línea (la lectura de `cargar_corpus` de clase); la usan crear el
    índice y cargarlo para buscar."""
    return [json.loads(line) for line in chunks_file.read_text(encoding="utf-8").splitlines()]


@dataclass(frozen=True, slots=True)
class IndexSummary:
    """Lo que enseña el comando al terminar, como el dict que devuelve `crear()` de clase."""

    model: str
    dimensions: int
    chunks: int
    seconds: float
    path: Path


def build_index(chunks_file: Path, index_dir: Path, progress: bool = False) -> IndexSummary:
    """Pasa el `indexed_text` de cada fragmento a vector y guarda el índice, la ficha y sus datos en `index_dir`.
    Sin `chunks_file`, para antes de tocar nada (como `cargar_corpus` de clase)."""
    if not chunks_file.exists():
        raise SystemExit(f"Falta {chunks_file}: ejecuta antes python -m rag.chunking")
    chunks = read_chunks(chunks_file)
    started = time.time()
    vectors = embed([c["indexed_text"] for c in chunks], progress=progress)
    seconds = round(time.time() - started, 1)
    index = faiss.IndexFlatIP(vectors.shape[1])  # Flat no se entrena (guía §9.1)
    index.add(vectors)
    # Como `ruta.unlink()` de `crear` de clase: el índice viejo se borra ya calculados los vectores (si fallan, sigue
    # sirviendo) y `info.json` el primero; como se escribe el último, si algo falla al escribir no queda `info.json` y
    # la búsqueda dice que no hay índice, en vez de juntar vectores nuevos con fichas viejas.
    for name in (INFO_FILE, INDEX_FILE, CHUNKS_FILE):
        (index_dir / name).unlink(missing_ok=True)
    index_dir.mkdir(parents=True, exist_ok=True)
    faiss.write_index(index, str(index_dir / INDEX_FILE))
    shutil.copyfile(chunks_file, index_dir / CHUNKS_FILE)
    summary = IndexSummary(MODEL, vectors.shape[1], len(chunks), seconds, index_dir)
    # La huella del índice (TRAVEL-019, `versions.index_version` del span `rag.search`): cambia si cambian los
    # fragmentos o el modelo, así cada búsqueda queda ligada al índice con el que se hizo.
    fingerprint = short_hash(MODEL + "\n" + chunks_file.read_text(encoding="utf-8"))
    info = {
        "model": summary.model,
        "dimensions": summary.dimensions,
        "chunks": summary.chunks,
        "seconds": seconds,
        "fingerprint": fingerprint,
    }
    (index_dir / INFO_FILE).write_text(json.dumps(info, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return summary
