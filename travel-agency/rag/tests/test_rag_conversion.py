"""TRAVEL-015: convertir el corpus del RAG a Markdown con metadata (front matter y páginas marcadas)."""

from pathlib import Path
from typing import Any

import yaml
from conversion_corpus import COMPANY_DOC

from rag.conversion import convert_corpus


def split_front_matter(markdown: bytes) -> tuple[dict[str, Any], bytes]:
    """Separa el bloque YAML del principio (`---` … `---`) del cuerpo del Markdown."""
    empty, front, body = markdown.split(b"---\n", 2)
    assert empty == b"", "el Markdown no empieza con el front matter"
    return yaml.safe_load(front), body


def convert(corpus: Path, tmp_path: Path) -> Path:
    output = tmp_path / "markdown"
    convert_corpus(corpus, output, readings_dir=tmp_path / "readings", ocr_documents=frozenset())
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
