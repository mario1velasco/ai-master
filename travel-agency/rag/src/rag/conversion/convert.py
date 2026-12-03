"""Del corpus original (`rag/corpus/`) a Markdown con front matter (`rag/markdown/`).

Cada documento se escribe con un bloque YAML delante con los datos de su fuente; el cuerpo es el documento.
Los Markdown propios se copian tal cual, como la rama «text» de `convert_docs.py` (skill any-to-any).
"""

import re
from pathlib import Path
from typing import Any

import yaml

SOURCES_FILE = "SOURCES.md"
# Una fila de archivo empieza por «| » y una minúscula (la ruta), como el `grep '^| [a-z]'` de rag/AGENTS.md.
SOURCE_ROW = re.compile(r"^\| [a-z]")
MISSING = "—"
COMPANY_FOLDER = "empresa"


def read_sources(corpus_dir: Path) -> dict[str, dict[str, str]]:
    """Las filas de `SOURCES.md` por ruta del archivo, con las columnas sin el «—» de los datos que no existen.

    Parte cada fila por « | », como el `awk -F' \\| '` de rag/AGENTS.md.
    """
    keys = ("source", "title", "url", "downloaded", "license", "folder", "in_git", "sha256")
    rows: dict[str, dict[str, str]] = {}
    for line in (corpus_dir / SOURCES_FILE).read_text(encoding="utf-8").splitlines():
        if not SOURCE_ROW.match(line):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split(" | ")]
        row = {key: value for key, value in zip(keys, cells, strict=True) if value != MISSING}
        rows[row["source"]] = row
    return rows


def source_metadata(row: dict[str, str]) -> dict[str, Any]:
    """Los datos del documento entero que van al front matter, en el orden del ticket."""
    metadata: dict[str, Any] = {"source": row["source"], "title": row["title"]}
    if "url" in row:
        metadata["url"] = row["url"]
    metadata["license"] = row["license"]
    metadata["folder"] = row["folder"]
    metadata["official"] = row["folder"] != COMPANY_FOLDER
    if "sha256" in row:
        metadata["sha256"] = row["sha256"]
    return metadata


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
    sources = read_sources(corpus_dir)
    for source in sorted(corpus_dir.rglob("*.md")):
        relative = source.relative_to(corpus_dir)
        if relative == Path(SOURCES_FILE):
            continue
        metadata = source_metadata(sources[relative.as_posix()]) | {"method": "copy", "reviewed": True}
        target = output_dir / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(front_matter(metadata) + source.read_bytes())
