"""Comando del troceo: `python -m rag.chunking` (desde `travel-agency/`).

Como `python -m rag.conversion`: argparse con las carpetas del proyecto por defecto.
"""

import argparse
from pathlib import Path

from rag.chunking.chunk import chunk_corpus
from rag.chunking.common import CHUNK_OVERLAP, CHUNK_SIZE
from rag.constants import CHUNKS_PATH, MARKDOWN_DIR, TABIJI_DIR


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Trocea el Markdown del corpus y tabiji en fragmentos con ficha (TRAVEL-017 y TRAVEL-018)."
    )
    parser.add_argument("--markdown", type=Path, default=MARKDOWN_DIR, help="Carpeta del Markdown de la fase 4.")
    parser.add_argument("--tabiji", type=Path, default=TABIJI_DIR, help="Carpeta de los Parquet de tabiji.")
    parser.add_argument("--out", type=Path, default=CHUNKS_PATH, help="Archivo JSONL de los fragmentos.")
    parser.add_argument(
        "--only", choices=["markdown", "tabiji"], help="Solo esa parte, con sus ids desde 0 (para revisarla)."
    )
    parser.add_argument(
        "--chunk-size",
        type=int,
        default=CHUNK_SIZE,
        help=f"Caracteres por trozo del Markdown (por defecto {CHUNK_SIZE}).",
    )
    parser.add_argument(
        "--chunk-overlap",
        type=int,
        default=CHUNK_OVERLAP,
        help=f"Caracteres de solape entre trozos seguidos (por defecto {CHUNK_OVERLAP}).",
    )
    args = parser.parse_args(argv)
    with_markdown, with_tabiji = args.only != "tabiji", args.only != "markdown"
    summary = chunk_corpus(
        args.markdown if with_markdown else None,
        args.out,
        args.tabiji if with_tabiji else None,
        args.chunk_size,
        args.chunk_overlap,
    )
    chunking = f" (troceo {args.chunk_size}/{args.chunk_overlap})"
    parts = [f"{summary.documents} documentos, {summary.chunks} fragmentos{chunking}"] if with_markdown else []
    if with_tabiji:
        parts.append(f"tabiji: {summary.tabiji_chunks} fragmentos")
    print(f"{' + '.join(parts)} → {args.out}")


if __name__ == "__main__":
    main()
