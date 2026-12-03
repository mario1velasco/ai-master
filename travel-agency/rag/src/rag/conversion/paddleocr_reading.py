"""Leer un PDF con PaddleOCR-VL y guardar la lectura (TRAVEL-016), como `08_leer_documentos.py --guardar` (tema 7 S3).

Se lanza como archivo con el entorno aparte (`rag/conversion/requirements_ocr.txt`), desde `travel-agency/`:

    .venv-ocr/bin/python rag/src/rag/conversion/paddleocr_reading.py --page 34    # medir una página (AC-1)
    .venv-ocr/bin/python rag/src/rag/conversion/paddleocr_reading.py              # leer todo y guardarlo

Solo usa la biblioteca estándar, PyMuPDF y PaddleOCR (cargado dentro de `_paddle()`, como en clase): no importa nada
de `rag`, que necesita dependencias que `.venv-ocr` no tiene. La lectura se guarda en `readings/`, en la misma ruta
que el PDF en el corpus y con `.json`; la conversión (`python -m rag.conversion`, TRAVEL-015) la lee desde ahí.
"""

import argparse
import hashlib
from importlib import import_module
from pathlib import Path
from types import ModuleType
from typing import Any

RAG_DIR = Path(__file__).resolve().parents[3]
CORPUS_DIR = RAG_DIR / "corpus"
READINGS_DIR = RAG_DIR / "conversion" / "readings"
DOCUMENT = "salud/sanidad_la_salud_tambien_viaja_2025.pdf"
SOURCES_FILE = "SOURCES.md"


def source_sha256(corpus_dir: Path, document: str) -> str | None:
    """La huella de la fila de `document` en `SOURCES.md` (última columna, partida por « | » como en rag/AGENTS.md)."""
    for line in (corpus_dir / SOURCES_FILE).read_text(encoding="utf-8").splitlines():
        if line.startswith(f"| {document} | "):
            return line.strip().strip("|").split(" | ")[-1].strip()
    return None


def check_pdf(corpus_dir: Path, document: str) -> Path:
    """El PDF, si su huella es la de su fila de `SOURCES.md`; si no, para sin leer nada (AC-5)."""
    pdf = corpus_dir / document
    expected = source_sha256(corpus_dir, document)
    if expected is None:
        raise SystemExit(f"{document} no tiene fila en SOURCES.md: no se lee.")
    with pdf.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    if digest != expected:
        raise SystemExit(
            f"La huella de {document} ({digest}) no coincide con la de SOURCES.md ({expected}): no se lee. "
            "Vuelve a descargarlo o actualiza su fila."
        )
    return pdf


def _paddle() -> ModuleType:
    try:
        return import_module("paddleocr")
    except ImportError:
        raise SystemExit(
            "PaddleOCR no está en este entorno. Lánzalo con el entorno aparte:\n"
            "  .venv-ocr/bin/python rag/src/rag/conversion/paddleocr_reading.py ...\n"
            "(cómo crearlo, en rag/conversion/requirements_ocr.txt)."
        ) from None


_MODELS: dict[str, Any] = {}


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Leer un PDF con PaddleOCR-VL y guardar la lectura (TRAVEL-016).")
    ap.add_argument("--corpus", type=Path, default=CORPUS_DIR, help="Carpeta del corpus, con su SOURCES.md.")
    ap.add_argument("--readings", type=Path, default=READINGS_DIR, help="Carpeta de las lecturas guardadas.")
    ap.add_argument("--document", default=DOCUMENT, help="Ruta del PDF dentro del corpus.")
    a = ap.parse_args(argv)
    check_pdf(a.corpus, a.document)


if __name__ == "__main__":
    main()
