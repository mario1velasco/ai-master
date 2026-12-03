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
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pymupdf
import yaml
from bs4 import BeautifulSoup
from markitdown import MarkItDown, StreamInfo

from contracts.metrics import Component, ConversionMethod, ConversionMetrics
from rag.conversion.reading import READER, check_with_text_layer, clean_markdown, load_reading, review_summary
from rag.conversion.second_reader import compare_second, second_reader, second_reader_warnings
from telemetry import span

SOURCES_FILE = "SOURCES.md"
# Una fila de archivo empieza por «| » y una minúscula (la ruta), como el `grep '^| [a-z]'` de rag/AGENTS.md.
SOURCE_ROW = re.compile(r"^\| [a-z]")
MISSING = "—"
COMPANY_FOLDER = "empresa"
# tabiji (Parquet, registros y no documentos) tiene su propio lector en la fase 8: no pasa por la conversión.
SKIPPED_FOLDERS = frozenset({"general"})
TABLE_ROW = re.compile(r"^\|")
# Una página con menos caracteres se considera sin capa de texto (MIN_PAGE_CHARS de inventory.py, any-to-any).
MIN_PAGE_CHARS = 25


@dataclass(slots=True)
class ConversionSummary:
    """Resumen del lote (como `conversion.json` de any-to-any): qué se convirtió, qué falló y con qué avisos.

    Attributes:
        converted: Rutas de los originales convertidos, relativas al corpus.
        failed: Ruta → motivo del fallo.
        warnings: Ruta → avisos de un documento convertido (solo los que tienen alguno).
    """

    converted: list[str] = field(default_factory=list)
    failed: dict[str, str] = field(default_factory=dict)
    warnings: dict[str, list[str]] = field(default_factory=dict)


def count_tables(text: str) -> int:
    """Tablas Markdown: bloques de líneas seguidas que empiezan por «|»."""
    tables, inside = 0, False
    for line in text.splitlines():
        row = bool(TABLE_ROW.match(line))
        tables += row and not inside
        inside = row
    return tables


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


def is_empty_page(text: str) -> bool:
    return len(text.strip()) < MIN_PAGE_CHARS


def read_pdf_text(path: Path) -> tuple[str, int, list[int]]:
    """El texto de la capa de texto de cada página, tal cual, con su marca delante; las páginas y las vacías."""
    parts: list[str] = []
    empty: list[int] = []
    with pymupdf.open(path) as doc:
        for number, page in enumerate(doc, 1):
            text = page.get_text()
            if is_empty_page(text):
                empty.append(number)
            parts.append(page_marker(number) + text + ("" if text.endswith("\n") or not text else "\n"))
        return "".join(parts), len(doc), empty


def read_saved_reading(path: Path) -> tuple[str, int, list[int]]:
    """Las páginas de una lectura guardada de PaddleOCR-VL, limpias, cada una con su marca «sin revisar» y la
    comprobación de sus cifras con la capa de texto (el campo `lectura` de `fichas()` en lectura.py)."""
    pages = load_reading(path)["paginas"]
    parts: list[str] = []
    empty = [page["n"] for page in pages if is_empty_page(page["capa_texto"])]
    for page in pages:
        text = clean_markdown(page["vl"]["markdown"])
        note = f"{READER} · sin revisar · " + review_summary(check_with_text_layer(text, page["capa_texto"]))
        parts.append(page_marker(page["n"], note) + text + ("\n" if text else ""))
    return "".join(parts), len(pages), empty


def read_html_main(path: Path) -> str:
    """El `<main>` de la página, en Markdown."""
    main = BeautifulSoup(path.read_bytes(), "html.parser").find("main")
    stream = io.BytesIO(str(main).encode("utf-8"))
    result = MarkItDown(enable_plugins=False).convert_stream(stream, stream_info=StreamInfo(extension=".html"))
    return (result.text_content or "").strip() + "\n"


def front_matter(metadata: dict[str, Any]) -> bytes:
    """El bloque YAML que abre cada Markdown convertido, en el orden de las claves."""
    return b"---\n" + yaml.safe_dump(metadata, sort_keys=False, allow_unicode=True).encode("utf-8") + b"---\n"


def corpus_files(corpus_dir: Path) -> list[Path]:
    """Los originales que se convierten: sin `SOURCES.md`, sin ocultos (`.gitkeep`, como inventory.py) ni tabiji."""
    files = []
    for path in sorted(corpus_dir.rglob("*")):
        relative = path.relative_to(corpus_dir)
        if not path.is_file() or relative == Path(SOURCES_FILE) or path.name.startswith("."):
            continue
        if relative.parts[0] in SKIPPED_FOLDERS:
            continue
        files.append(path)
    return files


def convert_corpus(
    corpus_dir: Path, output_dir: Path, *, readings_dir: Path, ocr_documents: frozenset[str]
) -> ConversionSummary:
    """Convierte cada original de `corpus_dir` a `output_dir/<misma ruta>.md`.

    Args:
        corpus_dir: Carpeta del corpus original, con su `SOURCES.md`.
        output_dir: Carpeta donde se escriben los Markdown.
        readings_dir: Carpeta con las lecturas guardadas de PaddleOCR-VL (TRAVEL-016).
        ocr_documents: Rutas, relativas a `corpus_dir`, de los PDF que se leen con PaddleOCR-VL.

    Returns:
        El resumen del lote. Cada documento deja un evento `ConversionMetrics` (span `conversion.document`) y el
        lote, el span padre `conversion.corpus` con los recuentos.
    """
    summary = ConversionSummary()
    sources = read_sources(corpus_dir)
    with span("conversion.corpus", component=Component.conversion) as batch:
        for source in corpus_files(corpus_dir):
            relative = source.relative_to(corpus_dir)
            with span("conversion.document", component=Component.conversion, metrics_cls=ConversionMetrics) as s:
                metadata = source_metadata(sources[relative.as_posix()])
                pages: int | None = None
                empty: list[int] = []
                if source.suffix == ".md":
                    method = ConversionMethod.copy
                    body = source.read_bytes()
                elif relative.as_posix() in ocr_documents:
                    method = ConversionMethod.paddleocr_vl
                    text, pages, empty = read_saved_reading(readings_dir / f"{source.stem}.json")
                    body = text.encode("utf-8")
                elif source.suffix == ".html":
                    method = ConversionMethod.html
                    body = read_html_main(source).encode("utf-8")
                else:
                    method = ConversionMethod.text
                    text, pages, empty = read_pdf_text(source)
                    body = text.encode("utf-8")
                metadata["method"] = str(method)
                if pages is not None:
                    metadata["pages"] = pages
                metadata["reviewed"] = method is not ConversionMethod.paddleocr_vl
                if empty:
                    metadata["empty_pages"] = empty
                warnings = [f"página {n} sin texto" for n in empty]
                words = {"missing_count": 0, "extra_count": 0}
                if method in (ConversionMethod.text, ConversionMethod.html):
                    # En PDF los números de las listas son texto; en HTML, numeración automática (convert_docs.py).
                    words = compare_second(
                        body.decode("utf-8"), second_reader(source), list_numbers=method is ConversionMethod.text
                    )
                    warnings += second_reader_warnings(words)
                target = (output_dir / relative).with_suffix(".md")
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(front_matter(metadata) + body)
                output = body.decode("utf-8")
                s.output_text = output
                s.fields = {
                    "file": relative.as_posix(),
                    "format": source.suffix.lstrip("."),
                    "method": method,
                    "pages": pages,
                    "tables": count_tables(output),
                    "empty_pages": empty,
                    "missing_words": words["missing_count"],
                    "added_words": words["extra_count"],
                    "warnings": warnings,
                }
                summary.converted.append(relative.as_posix())
                if warnings:
                    summary.warnings[relative.as_posix()] = warnings
        batch.attributes = {
            "documents": len(summary.converted) + len(summary.failed),
            "converted": len(summary.converted),
            "failed": len(summary.failed),
            "with_warnings": len(summary.warnings),
        }
    return summary
