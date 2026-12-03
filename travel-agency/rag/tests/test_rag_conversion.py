"""TRAVEL-015: convertir el corpus del RAG a Markdown con metadata (front matter y páginas marcadas)."""

import re
from pathlib import Path
from typing import Any

import yaml
from conversion_corpus import (
    COMPANY_DOC,
    HTML_DOC,
    HTML_MAIN_TEXT,
    HTML_MENU_TEXT,
    LAW_DOC,
    LAW_PAGES,
    LAW_URL,
    OCR_DOC,
    READINGS_DIR,
    sha256,
)

from rag.conversion import convert_corpus


def split_front_matter(markdown: bytes) -> tuple[dict[str, Any], bytes]:
    """Separa el bloque YAML del principio (`---` … `---`) del cuerpo del Markdown."""
    empty, front, body = markdown.split(b"---\n", 2)
    assert empty == b"", "el Markdown no empieza con el front matter"
    return yaml.safe_load(front), body


PAGE_MARKER = re.compile(r"^<!-- página (\d+)[^>]*-->$", re.M)


def pages_of(body: str) -> dict[int, str]:
    """El texto de cada página del cuerpo, por el número de su marca `<!-- página N -->`."""
    parts = PAGE_MARKER.split(body)
    assert parts[0] == "", "hay texto antes de la primera marca de página"
    return {int(number): text for number, text in zip(parts[1::2], parts[2::2], strict=True)}


def convert(corpus: Path, tmp_path: Path) -> Path:
    output = tmp_path / "markdown"
    convert_corpus(corpus, output, readings_dir=tmp_path / READINGS_DIR, ocr_documents=frozenset({OCR_DOC}))
    return output


def test_company_doc_body_is_identical(corpus: Path, tmp_path: Path) -> None:
    output = convert(corpus, tmp_path)

    front, body = split_front_matter((output / COMPANY_DOC).read_bytes())

    assert body == (corpus / COMPANY_DOC).read_bytes()
    assert front["method"] == "copy"
    assert front["reviewed"] is True


def test_front_matter_comes_from_sources_row(corpus: Path, tmp_path: Path) -> None:
    output = convert(corpus, tmp_path)

    front, _ = split_front_matter((output / COMPANY_DOC).read_bytes())

    # La fila de empresa/ lleva «—» en URL y huella: esas claves no aparecen.
    assert front == {
        "source": COMPANY_DOC,
        "title": "Viajes Nimbo · Política de cancelación y reembolsos",
        "license": "Apache 2.0 (nuestros)",
        "folder": "empresa",
        "official": False,
        "method": "copy",
        "reviewed": True,
    }


def test_law_pdf_keeps_text_layer_with_page_markers(corpus: Path, tmp_path: Path) -> None:
    output = convert(corpus, tmp_path)

    front, body = split_front_matter((output / LAW_DOC).with_suffix(".md").read_bytes())
    pages = pages_of(body.decode("utf-8"))

    assert list(pages) == [1, 2]
    assert [text.split() for text in pages.values()] == [text.split() for text in LAW_PAGES]
    assert front["method"] == "text"
    assert front["pages"] == 2
    assert front["reviewed"] is True
    # La otra mitad del AC-5: una fuente oficial con URL y huella en su fila.
    assert front["url"] == LAW_URL
    assert front["sha256"] == sha256(corpus / LAW_DOC)
    assert front["official"] is True


def test_html_keeps_only_main(corpus: Path, tmp_path: Path) -> None:
    output = convert(corpus, tmp_path)

    front, body = split_front_matter((output / HTML_DOC).with_suffix(".md").read_bytes())
    text = body.decode("utf-8")

    assert all(phrase in text for phrase in HTML_MAIN_TEXT)
    assert not [phrase for phrase in HTML_MENU_TEXT if phrase in text]
    assert front["method"] == "html"


def test_ocr_pdf_is_built_from_saved_reading_unreviewed(corpus: Path, tmp_path: Path) -> None:
    output = convert(corpus, tmp_path)

    front, body = split_front_matter((output / OCR_DOC).with_suffix(".md").read_bytes())
    text = body.decode("utf-8")

    # La marca dice quién leyó la página y cómo salió la comprobación con la capa de texto (resumen_revision de
    # lectura.py): el 45 está en la capa; el 10 de la tabla, no.
    assert text.splitlines()[0] == (
        "<!-- página 1 · PaddleOCR-VL-1.6 · sin revisar · "
        "1/2 valores en la capa de texto; 1 solo en la imagen (SIN COMPROBAR): 10 -->"
    )
    assert "| Vacuna | Validez |" in text.splitlines()
    assert "| Fiebre amarilla | 10 años |" in text.splitlines()
    assert "<table" not in text
    assert front["method"] == "paddleocr-vl"
    assert front["pages"] == 1
    assert front["reviewed"] is False
