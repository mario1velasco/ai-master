"""Comando del troceo: `python -m rag.chunking` (desde `travel-agency/`).

Como `python -m rag.conversion`: argparse con las carpetas del proyecto por defecto.
"""

import argparse
from pathlib import Path

from rag.chunking.chunk import chunk_corpus

RAG_DIR = Path(__file__).resolve().parents[3]
MARKDOWN_DIR = RAG_DIR / "markdown"
CHUNKS_FILE = RAG_DIR / "chunks" / "chunks.jsonl"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Trocea el Markdown del corpus en fragmentos con ficha (TRAVEL-017).")
    parser.add_argument("--markdown", type=Path, default=MARKDOWN_DIR, help="Carpeta del Markdown de la fase 4.")
    parser.add_argument("--out", type=Path, default=CHUNKS_FILE, help="Archivo JSONL de los fragmentos.")
    args = parser.parse_args(argv)
    summary = chunk_corpus(args.markdown, args.out)
    print(f"{summary.documents} documentos, {summary.chunks} fragmentos → {args.out}")


if __name__ == "__main__":
    main()
