"""Leer y escribir los archivos que se pasan los pasos del RAG: el Markdown de la conversión y `chunks.jsonl`.

Solo biblioteca estándar, a propósito: lo importan la conversión, el troceo, la indexación y la búsqueda sin cargar
librerías pesadas (la búsqueda no debe cargar las de convertir PDF). Lo que no sea leer o escribir estos archivos no va
aquí.
"""

import json
from pathlib import Path
from typing import Any


def write_via_temp_file(path: Path, content: bytes) -> None:
    """Escribe primero un `.tmp` y después lo pone en su sitio con `replace`: así nunca queda un archivo a medias con
    su nombre (`_write_json` de `database/schema.py`, de `write_json` del tema 5)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_bytes(content)
    temporary.replace(path)


def write_chunks(chunks_file: Path, chunks: list[dict[str, Any]]) -> None:
    """Un fragmento JSON por línea (`main()` de `10_corpus.py`), escrito vía `.tmp`."""
    write_via_temp_file(chunks_file, "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in chunks).encode("utf-8"))


def read_chunks(chunks_file: Path) -> list[dict[str, Any]]:
    """Los fragmentos de un `chunks.jsonl`, uno por línea (la lectura de `cargar_corpus` de `11_indice.py`)."""
    return [json.loads(line) for line in chunks_file.read_text(encoding="utf-8").splitlines()]
