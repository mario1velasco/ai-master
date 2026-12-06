"""Comando del índice: `python -m rag.indexing` (desde `travel-agency/`).

Como `main()` y `vista_indice()` de `11_indice.py` del tema 7 S2, con argparse y las carpetas del proyecto por defecto
como `python -m rag.chunking`.
"""

import argparse
from pathlib import Path

from rag.constants import CHUNKS_PATH, INDEX_DIR
from rag.indexing.index import build_index


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Crea el índice del RAG: un vector por fragmento (TRAVEL-019).")
    parser.add_argument("--chunks", type=Path, default=CHUNKS_PATH, help="Fragmentos de python -m rag.chunking.")
    parser.add_argument("--out", type=Path, default=INDEX_DIR, help="Carpeta del índice.")
    args = parser.parse_args(argv)
    summary = build_index(args.chunks, args.out, progress=True)
    total = f"{summary.chunks * summary.dimensions:,}".replace(",", ".")
    print(
        f"{summary.chunks} fragmentos × {summary.dimensions} dimensiones = {total} números · "
        f"{summary.seconds} s con {summary.model}\nGuardado: {summary.path}"
    )


if __name__ == "__main__":
    main()
