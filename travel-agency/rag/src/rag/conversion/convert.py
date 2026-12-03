"""Del corpus original (`rag/corpus/`) a Markdown con front matter (`rag/markdown/`).

Cada documento se escribe con un bloque YAML delante con los datos de su fuente; el cuerpo es el documento.
Los Markdown propios se copian tal cual, como la rama «text» de `convert_docs.py` (skill any-to-any).
"""

from pathlib import Path
from typing import Any

import yaml


def front_matter(metadata: dict[str, Any]) -> bytes:
    """El bloque YAML que abre cada Markdown convertido, en el orden de las claves."""
    return b"---\n" + yaml.safe_dump(metadata, sort_keys=False, allow_unicode=True).encode("utf-8") + b"---\n"


def convert_corpus(corpus_dir: Path, output_dir: Path, *, readings_dir: Path, ocr_documents: frozenset[str]) -> None:
    """Convierte cada original de `corpus_dir` a `output_dir/<misma ruta>.md`.

    Args:
        corpus_dir: Carpeta del corpus original, con su `SOURCES.md`.
        output_dir: Carpeta donde se escriben los Markdown.
        readings_dir: Carpeta con las lecturas guardadas de PaddleOCR-VL (TRAVEL-016).
        ocr_documents: Rutas, relativas a `corpus_dir`, de los PDF que se leen con PaddleOCR-VL.
    """
    for source in sorted(corpus_dir.rglob("*.md")):
        relative = source.relative_to(corpus_dir)
        if relative == Path("SOURCES.md"):
            continue
        target = output_dir / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(front_matter({"method": "copy", "reviewed": True}) + source.read_bytes())
