"""Del corpus original (`rag/corpus/`) a Markdown con front matter (`rag/markdown/`).

Cada documento se escribe con un bloque YAML delante con los datos de su fuente; el cuerpo es el documento.
Los Markdown propios se copian tal cual, como la rama «text» de `convert_docs.py` (skill any-to-any). Los PDF con
capa de texto se leen página a página con PyMuPDF, como `leer_pdf` de S2/10_corpus.py, y cada página empieza con
su marca `<!-- página N -->` para poder citarla. De cada HTML solo se convierte su `<main>` (fuera menús, cabecera y
pie del sitio, como `ruido_pdf` de 10_corpus.py quita logotipo y pie), con MarkItDown como `markitdown_text` de
`convert_docs.py`.
"""

import io
import re
from pathlib import Path
from typing import Any

import pymupdf
import yaml
from bs4 import BeautifulSoup
from markitdown import MarkItDown, StreamInfo

from rag.conversion.reading import READER, check_with_text_layer, clean_markdown, load_reading, review_summary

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


def page_marker(number: int, note: str = "") -> str:
    """Comentario invisible que abre cada página de un PDF (estilo de los comentarios de any-to-any)."""
    return f"<!-- página {number}{' · ' + note if note else ''} -->\n"


def read_pdf_text(path: Path) -> tuple[str, int]:
    """El texto de la capa de texto de cada página, tal cual, con su marca delante; y el número de páginas."""
    parts: list[str] = []
    with pymupdf.open(path) as doc:
        for number, page in enumerate(doc, 1):
            text = page.get_text()
            parts.append(page_marker(number) + text + ("" if text.endswith("\n") or not text else "\n"))
        return "".join(parts), len(doc)


def read_saved_reading(path: Path) -> tuple[str, int]:
    """Las páginas de una lectura guardada de PaddleOCR-VL, limpias, cada una con su marca «sin revisar» y la
    comprobación de sus cifras con la capa de texto (el campo `lectura` de `fichas()` en lectura.py)."""
    pages = load_reading(path)["paginas"]
    parts: list[str] = []
    for page in pages:
        text = clean_markdown(page["vl"]["markdown"])
        note = f"{READER} · sin revisar · " + review_summary(check_with_text_layer(text, page["capa_texto"]))
        parts.append(page_marker(page["n"], note) + text + ("\n" if text else ""))
    return "".join(parts), len(pages)


def read_html_main(path: Path) -> str:
    """El `<main>` de la página, en Markdown."""
    main = BeautifulSoup(path.read_bytes(), "html.parser").find("main")
    stream = io.BytesIO(str(main).encode("utf-8"))
    result = MarkItDown(enable_plugins=False).convert_stream(stream, stream_info=StreamInfo(extension=".html"))
    return (result.text_content or "").strip() + "\n"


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
    for source in sorted(path for path in corpus_dir.rglob("*") if path.is_file()):
        relative = source.relative_to(corpus_dir)
        if relative == Path(SOURCES_FILE):
            continue
        metadata = source_metadata(sources[relative.as_posix()])
        if source.suffix == ".md":
            metadata |= {"method": "copy", "reviewed": True}
            body = source.read_bytes()
        elif relative.as_posix() in ocr_documents:
            text, pages = read_saved_reading(readings_dir / f"{source.stem}.json")
            metadata |= {"method": "paddleocr-vl", "pages": pages, "reviewed": False}
            body = text.encode("utf-8")
        elif source.suffix == ".html":
            metadata |= {"method": "html", "reviewed": True}
            body = read_html_main(source).encode("utf-8")
        else:
            text, pages = read_pdf_text(source)
            metadata |= {"method": "text", "pages": pages, "reviewed": True}
            body = text.encode("utf-8")
        target = (output_dir / relative).with_suffix(".md")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(front_matter(metadata) + body)
