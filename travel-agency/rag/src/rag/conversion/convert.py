"""Del corpus original (`rag/corpus/`) a Markdown con front matter (`rag/markdown/`).

Cada documento se escribe con un bloque YAML delante con los datos de su fuente; el cuerpo es el documento.
Los Markdown propios se copian tal cual, como la rama «text» de `convert_docs.py` (skill any-to-any). Los PDF con
capa de texto se leen página a página con PyMuPDF, como `leer_pdf` de S2/10_corpus.py, y cada página empieza con
su marca `<!-- página N -->` para poder citarla. De cada HTML solo se convierte su `<main>` (fuera menús, cabecera y
pie del sitio, como `ruido_pdf` de 10_corpus.py quita logotipo y pie), con MarkItDown como `markitdown_text` de
`convert_docs.py`.
"""

import hashlib
import io
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pymupdf
import yaml
from bs4 import BeautifulSoup
from markitdown import MarkItDown, StreamInfo

from contracts.metrics import Component, ConversionMethod, ConversionMetrics, Status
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
# Motivos de fallo de un documento (en el resumen y en `error_type`).
NOT_IN_SOURCES = "not_in_sources"
SHA256_MISMATCH = "sha256_mismatch"
UNREADABLE = "unreadable"
MISSING_READING = "missing_reading"
INCOMPLETE_READING = "incomplete_reading"
TABLE_ROW = re.compile(r"^\|")
# Una página con menos caracteres se considera sin capa de texto (MIN_PAGE_CHARS de inventory.py, any-to-any).
MIN_PAGE_CHARS = 25
# Extensiones de HTML, sin distinguir mayúsculas (second_reader de convert_docs.py).
HTML_SUFFIXES = (".html", ".htm", ".xhtml")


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


class ConversionFailedError(Exception):
    """Un documento que no se convierte: `reason` es el motivo (en el resumen y en `error_type`)."""

    def __init__(self, reason: str, detail: str) -> None:
        super().__init__(f"{reason}: {detail}")
        self.reason = reason
        self.detail = detail


@dataclass(slots=True)
class Document:
    """Un documento ya leído: su cuerpo en Markdown, sus páginas (si es un PDF) y las que no tienen texto."""

    body: str
    pages: int | None = None
    empty_pages: list[int] = field(default_factory=list)
    images: int = 0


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


def read_pdf_text(path: Path) -> Document:
    """El texto de la capa de texto de cada página, tal cual, con su marca delante; las páginas y las vacías."""
    parts: list[str] = []
    empty: list[int] = []
    with pymupdf.open(path) as doc:
        for number, page in enumerate(doc, 1):
            text = page.get_text()
            if is_empty_page(text):
                empty.append(number)
            parts.append(page_marker(number) + text + ("" if text.endswith("\n") or not text else "\n"))
        return Document("".join(parts), len(doc), empty)


def read_saved_reading(path: Path, source: Path) -> Document:
    """Las páginas de una lectura guardada de PaddleOCR-VL, limpias, cada una con su marca «sin revisar» y la
    comprobación de sus cifras con la capa de texto (el campo `lectura` de `fichas()` en lectura.py)."""
    if not path.exists():
        # Como lectura_guardada de clase: decir qué falta y cómo se genera. Nunca se usa la capa de texto en su lugar.
        raise ConversionFailedError(
            MISSING_READING,
            f"falta la lectura guardada {path.name} en {path.parent}: genérala con PaddleOCR-VL en su entorno aparte "
            "(TRAVEL-016, rag/conversion/)",
        )
    pages = load_reading(path)["paginas"]
    # Desvío (AC-18): en clase la lectura puede tener solo las páginas pedidas; aquí la guía entra entera en el RAG.
    with pymupdf.open(source) as pdf:
        total = len(pdf)
    if missing := sorted(set(range(1, total + 1)) - {page["n"] for page in pages}):
        raise ConversionFailedError(
            INCOMPLETE_READING,
            f"a la lectura guardada {path.name} le faltan las páginas {', '.join(map(str, missing))} de {total}: "
            "vuelve a leerlas con PaddleOCR-VL (TRAVEL-016)",
        )
    parts: list[str] = []
    empty = [page["n"] for page in pages if is_empty_page(page["capa_texto"])]
    for page in pages:
        text = clean_markdown(page["vl"]["markdown"])
        note = f"{READER} · sin revisar · " + review_summary(check_with_text_layer(text, page["capa_texto"]))
        parts.append(page_marker(page["n"], note) + text + ("\n" if text else ""))
    return Document("".join(parts), len(pages), empty)


def comment_safe(s: str) -> str:
    return re.sub(r"-{2,}", "-", s).replace(">", "")


def clean_markitdown(md: str) -> tuple[str, int]:
    """Quita lo que MarkItDown añade y no está en el original: cada imagen pasa a un comentario invisible.

    Copia de `clean_markitdown` de `convert_docs.py` (any-to-any), sin lo de PowerPoint ni Word (aquí solo hay HTML).
    Devuelve el Markdown y el número de imágenes.
    """
    count = 0

    def image(m: re.Match[str]) -> str:
        nonlocal count
        count += 1
        alt, src = m.group(1).strip(), m.group(2).strip()
        src = "" if src.startswith("data:") else src
        return "<!-- imagen{}{} -->".format(
            ": " + comment_safe(alt) if alt else "", f" ({comment_safe(src)})" if src else ""
        )

    md = re.sub(r"!\[([^\]]*)\]\(([^)]*)\)", image, md)
    return md.strip() + "\n", count


def read_html_main(path: Path) -> Document:
    """El `<main>` de la página, en Markdown, y cuántas imágenes tenía (quedan como comentario)."""
    main = BeautifulSoup(path.read_bytes(), "html.parser").find("main")
    if main is None:
        raise ConversionFailedError(UNREADABLE, "la página no tiene <main>")
    stream = io.BytesIO(str(main).encode("utf-8"))
    result = MarkItDown(enable_plugins=False).convert_stream(stream, stream_info=StreamInfo(extension=".html"))
    body, images = clean_markitdown(result.text_content or "")
    return Document(body, images=images)


def front_matter(metadata: dict[str, Any]) -> bytes:
    """El bloque YAML que abre cada Markdown convertido, en el orden de las claves."""
    return b"---\n" + yaml.safe_dump(metadata, sort_keys=False, allow_unicode=True).encode("utf-8") + b"---\n"


def write_markdown(path: Path, content: bytes) -> None:
    """Escritura atómica: primero un `.tmp` y después `replace`, así nunca queda un Markdown a medias con su nombre
    (`_write_json` de `database/schema.py`, de `write_json` del tema 5)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_bytes(content)
    temporary.replace(path)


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


def file_sha256(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def checked_row(source: Path, relative: str, sources: dict[str, dict[str, str]]) -> dict[str, str]:
    """La fila del original en `SOURCES.md`, si la tiene y su huella cuadra (las de empresa/ no llevan huella)."""
    row = sources.get(relative)
    if row is None:
        raise ConversionFailedError(NOT_IN_SOURCES, "no tiene fila en SOURCES.md")
    if "sha256" in row and (digest := file_sha256(source)) != row["sha256"]:
        raise ConversionFailedError(SHA256_MISMATCH, f"la huella es {digest} y SOURCES.md dice {row['sha256']}")
    return row


def method_for(source: Path, relative: str, ocr_documents: frozenset[str]) -> ConversionMethod:
    suffix = source.suffix.lower()
    if suffix == ".md":
        return ConversionMethod.copy
    if relative in ocr_documents:
        return ConversionMethod.paddleocr_vl
    if suffix in HTML_SUFFIXES:
        return ConversionMethod.html
    return ConversionMethod.text


def read_document(source: Path, method: ConversionMethod, reading: Path) -> Document:
    """Lee el original con el lector de su método; si el lector falla, el documento es ilegible (`unreadable`)."""
    try:
        return _read(source, method, reading)
    except ConversionFailedError:
        raise
    except Exception as exc:  # como pdf_pages de inventory.py: un documento dañado se cuenta y el lote sigue
        raise ConversionFailedError(UNREADABLE, f"{type(exc).__name__}: {exc}") from exc


def _read(source: Path, method: ConversionMethod, reading: Path) -> Document:
    match method:
        case ConversionMethod.copy:
            return Document(source.read_text(encoding="utf-8"))
        case ConversionMethod.paddleocr_vl:
            return read_saved_reading(reading, source)
        case ConversionMethod.html:
            return read_html_main(source)
        case ConversionMethod.text:
            return read_pdf_text(source)


def convert_corpus(
    corpus_dir: Path, output_dir: Path, *, readings_dir: Path, ocr_documents: frozenset[str]
) -> ConversionSummary:
    """Convierte cada original de `corpus_dir` a `output_dir/<misma ruta>.md`.

    Un documento que falla no para el lote: queda en `failed` con su motivo y no se escribe su Markdown.

    Args:
        corpus_dir: Carpeta del corpus original, con su `SOURCES.md`.
        output_dir: Carpeta donde se escriben los Markdown.
        readings_dir: Carpeta con las lecturas guardadas de PaddleOCR-VL (TRAVEL-016), cada una en la misma ruta
            que su PDF en el corpus, con `.json` (`salud/<nombre>.json`).
        ocr_documents: Rutas, relativas a `corpus_dir`, de los PDF que se leen con PaddleOCR-VL.

    Returns:
        El resumen del lote. Cada documento deja un evento `ConversionMetrics` (span `conversion.document`) y el
        lote, el span padre `conversion.corpus` con los recuentos.
    """
    summary = ConversionSummary()
    sources = read_sources(corpus_dir)
    with span("conversion.corpus", component=Component.conversion) as batch:
        for source in corpus_files(corpus_dir):
            relative = source.relative_to(corpus_dir).as_posix()
            method = method_for(source, relative, ocr_documents)
            with span("conversion.document", component=Component.conversion, metrics_cls=ConversionMetrics) as s:
                s.fields = {"file": relative, "format": source.suffix.lstrip(".").lower(), "method": method}
                # Como process_unit de convert_docs.py: fuera la salida anterior antes de volver a convertir, así un
                # documento que ahora falla no deja su Markdown viejo.
                target = (output_dir / relative).with_suffix(".md")
                target.unlink(missing_ok=True)
                try:
                    row = checked_row(source, relative, sources)
                    doc = read_document(source, method, (readings_dir / relative).with_suffix(".json"))
                except ConversionFailedError as exc:
                    s.reject(exc.reason)
                    if exc.reason == UNREADABLE:
                        s.status = Status.error  # no es una regla que lo rechace: el lector falló
                    s.error_message = exc.detail[:500]
                    summary.failed[relative] = str(exc)
                    continue
                metadata = source_metadata(row) | {"method": str(method)}
                if doc.pages is not None:
                    metadata["pages"] = doc.pages
                metadata["reviewed"] = method is not ConversionMethod.paddleocr_vl
                if doc.empty_pages:
                    metadata["empty_pages"] = doc.empty_pages
                warnings = [f"página {n} sin texto" for n in doc.empty_pages]
                if doc.images:
                    warnings.append(
                        f"{doc.images} imagen(es) referenciadas: quedan como comentario <!-- imagen … --> "
                        "(no se lee su texto)"
                    )
                words = {"missing_count": 0, "extra_count": 0}
                if method in (ConversionMethod.text, ConversionMethod.html):
                    # En PDF los números de las listas son texto; en HTML, numeración automática (convert_docs.py).
                    second = second_reader(source)
                    if second.startswith("__ERROR__"):
                        warnings.append("el segundo lector falló: " + second[10:])
                    else:
                        words = compare_second(doc.body, second, list_numbers=method is ConversionMethod.text)
                        warnings += second_reader_warnings(words)
                write_markdown(target, front_matter(metadata) + doc.body.encode("utf-8"))
                s.output_text = doc.body
                s.fields |= {
                    "pages": doc.pages,
                    "tables": count_tables(doc.body),
                    "empty_pages": doc.empty_pages,
                    "missing_words": words["missing_count"],
                    "added_words": words["extra_count"],
                    "warnings": warnings,
                }
                summary.converted.append(relative)
                if warnings:
                    summary.warnings[relative] = warnings
        batch.attributes = {
            "documents": len(summary.converted) + len(summary.failed),
            "converted": len(summary.converted),
            "failed": len(summary.failed),
            "with_warnings": len(summary.warnings),
        }
    return summary
