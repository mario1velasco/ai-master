"""Comando de la conversión del corpus: `python -m rag.conversion` (desde `travel-agency/`).

Como `main()` de `database.seed`: argparse con las carpetas del proyecto por defecto. Sin PaddleOCR ni red: los PDF
que se leen con PaddleOCR-VL usan su lectura guardada (TRAVEL-016).
"""

import argparse
from pathlib import Path

from rag.conversion.convert import convert_corpus

RAG_DIR = Path(__file__).resolve().parents[3]
CORPUS_DIR = RAG_DIR / "corpus"
MARKDOWN_DIR = RAG_DIR / "markdown"
READINGS_DIR = RAG_DIR / "conversion" / "readings"
# PDF cuya capa de texto existe pero está rota (frases duplicadas, palabras partidas): se leen con PaddleOCR-VL.
OCR_DOCUMENTS = frozenset({"salud/sanidad_la_salud_tambien_viaja_2025.pdf"})


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Convierte el corpus del RAG a Markdown con metadata (TRAVEL-015).")
    parser.add_argument("--corpus", type=Path, default=CORPUS_DIR, help="Carpeta del corpus, con su SOURCES.md.")
    parser.add_argument("--out", type=Path, default=MARKDOWN_DIR, help="Carpeta donde se escriben los Markdown.")
    parser.add_argument(
        "--readings", type=Path, default=READINGS_DIR, help="Carpeta de las lecturas guardadas de PaddleOCR-VL."
    )
    args = parser.parse_args(argv)
    summary = convert_corpus(args.corpus, args.out, readings_dir=args.readings, ocr_documents=OCR_DOCUMENTS)
    for file, warnings in summary.warnings.items():
        print(f"AVISO {file}:")
        for warning in warnings:
            print(f"  - {warning}")
    for file, reason in summary.failed.items():
        print(f"FALLIDO {file}: {reason}")
    print(f"{len(summary.converted)} convertidos, {len(summary.failed)} fallidos, {len(summary.warnings)} con avisos")


if __name__ == "__main__":
    main()
