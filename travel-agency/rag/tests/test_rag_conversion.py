"""TRAVEL-015: convertir el corpus del RAG a Markdown con metadata (front matter y páginas marcadas)."""

import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pymupdf
import pytest
import yaml
from conversion_corpus import (
    COMPANY_DOC,
    HTML_DOC,
    HTML_MAIN_TEXT,
    HTML_MENU_TEXT,
    HTML_TEXT,
    LAW_DOC,
    LAW_PAGES,
    LAW_URL,
    OCR_DOC,
    OCR_READING,
    READINGS_DIR,
    add_source,
    pdf_bytes,
    sha256,
    write_reading,
)
from pypdf.errors import PdfReadError

from contracts.metrics import Component, ConversionMetrics, Status
from rag.conversion import ConversionSummary, convert_corpus
from rag.conversion.__main__ import main
from telemetry import Event, events_path, read_events


def split_front_matter(markdown: bytes) -> tuple[dict[str, Any], bytes]:
    """Separa el bloque YAML del principio (`---` … `---`) del cuerpo del Markdown."""
    empty, front, body = markdown.split(b"---\n", 2)
    assert empty == b"", "el Markdown no empieza con el front matter"
    return yaml.safe_load(front), body


PAGE_MARKER = re.compile(r"^<!-- página (\d+)[^>]*-->\n?", re.M)


def pages_of(body: str) -> dict[int, str]:
    """El texto de cada página del cuerpo, por el número de su marca `<!-- página N -->`."""
    parts = PAGE_MARKER.split(body)
    assert parts[0] == "", "hay texto antes de la primera marca de página"
    return {int(number): text for number, text in zip(parts[1::2], parts[2::2], strict=True)}


def convert(corpus: Path, tmp_path: Path) -> Path:
    output = tmp_path / "markdown"
    run(corpus, tmp_path)
    return output


def run(corpus: Path, tmp_path: Path) -> ConversionSummary:
    return convert_corpus(
        corpus, tmp_path / "markdown", readings_dir=tmp_path / READINGS_DIR, ocr_documents=frozenset({OCR_DOC})
    )


def conversion_events() -> list[Event]:
    return read_events(events_path(Component.conversion, datetime.now(UTC).date()))


def document_event(doc: str) -> ConversionMetrics:
    """El único evento `ConversionMetrics` del documento `doc`."""
    [event] = [
        e.metrics for e in conversion_events() if isinstance(e.metrics, ConversionMetrics) and e.metrics.file == doc
    ]
    return event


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


@pytest.mark.parametrize("suffix", [".HTM", ".htm", ".xhtml"])
def test_html_suffix_ignores_case_and_variants(corpus: Path, tmp_path: Path, suffix: str) -> None:
    doc = f"seguridad/easa/otra_pagina{suffix}"
    add_source(corpus, doc, HTML_TEXT.encode("utf-8"), folder="seguridad")

    summary = run(corpus, tmp_path)

    front, body = split_front_matter((tmp_path / "markdown" / doc).with_suffix(".md").read_bytes())
    text = body.decode("utf-8")
    assert all(phrase in text for phrase in HTML_MAIN_TEXT)
    assert not [phrase for phrase in HTML_MENU_TEXT if phrase in text]
    assert front["method"] == "html"
    assert document_event(doc).format == suffix.lstrip(".").lower()
    assert summary.failed == {}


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


def test_each_document_writes_event_and_batch_summary(corpus: Path, tmp_path: Path) -> None:
    summary = run(corpus, tmp_path)

    events = conversion_events()
    documents = {e.metrics.file: e.metrics for e in events if isinstance(e.metrics, ConversionMetrics)}
    batch = [e.metrics for e in events if e.metrics.name == "conversion.corpus"]

    assert {file: (m.format, m.method) for file, m in documents.items()} == {
        COMPANY_DOC: ("md", "copy"),
        LAW_DOC: ("pdf", "text"),
        HTML_DOC: ("html", "html"),
        OCR_DOC: ("pdf", "paddleocr-vl"),
    }
    law = documents[LAW_DOC]
    assert law.pages == 2
    assert law.ms_per_page is not None
    assert law.output_chars is not None
    assert law.output_chars > 0
    assert law.empty_pages == []
    assert (law.missing_words, law.added_words) == (0, 0)
    assert documents[OCR_DOC].tables == 1
    assert documents[COMPANY_DOC].pages is None
    # El resumen del lote: un evento padre de los cuatro y el valor devuelto.
    assert len(batch) == 1
    assert {m.parent_span_id for m in documents.values()} == {batch[0].span_id}
    assert batch[0].attributes == {"documents": 4, "converted": 4, "failed": 0, "with_warnings": 0}
    assert sorted(summary.converted) == sorted(documents)
    assert summary.failed == {}
    assert summary.warnings == {}


def test_textless_page_is_flagged_not_filled(corpus: Path, tmp_path: Path) -> None:
    doc = "leyes/directiva_ue_2015_2302.pdf"
    add_source(
        corpus,
        doc,
        pdf_bytes(("DIRECTIVA (UE) 2015/2302\nArtículo 1\nObjeto y ámbito de aplicación.", "")),
        folder="leyes",
    )

    summary = run(corpus, tmp_path)

    front, body = split_front_matter((tmp_path / "markdown" / doc).with_suffix(".md").read_bytes())
    event = document_event(doc)
    assert pages_of(body.decode("utf-8"))[2] == ""
    assert front["empty_pages"] == [2]
    assert event.empty_pages == [2]
    assert summary.warnings[doc] == ["página 2 sin texto"]
    assert event.warnings == ["página 2 sin texto"]


def pdf_with_text_off_page() -> bytes:
    """Un PDF con una nota fuera del área visible: PyMuPDF la recorta y pypdf (el segundo lector) la lee."""
    with pymupdf.open() as doc:
        page = doc.new_page()
        page.insert_text((72, 72), "Texto visible del artículo uno sobre el reembolso.")
        page.insert_text((72, -40), "Nota fuera de pagina")
        return doc.tobytes()


TEMPLATE_HTML = (
    b"<html><body><main><p>Texto visible.</p><template><p>Plantilla oculta</p></template></main></body></html>"
)


@pytest.mark.parametrize(
    ("doc", "content", "folder", "words", "warning"),
    [
        (
            "leyes/ley_con_nota.pdf",
            pdf_with_text_off_page(),
            "leyes",
            (4, 0),
            "OMITIDO? 4 palabra(s) del segundo lector no están en el Markdown: Nota, fuera, de, pagina",
        ),
        (
            "salud/pagina_con_plantilla.html",
            TEMPLATE_HTML,
            "salud",
            (0, 2),
            "AÑADIDO? 2 palabra(s) del Markdown no las ve el segundo lector: Plantilla, oculta",
        ),
    ],
)
def test_second_reader_flags_missing_or_added_words(
    corpus: Path, tmp_path: Path, doc: str, content: bytes, folder: str, words: tuple[int, int], warning: str
) -> None:
    add_source(corpus, doc, content, folder=folder)

    summary = run(corpus, tmp_path)

    event = document_event(doc)
    assert (event.missing_words, event.added_words) == words
    assert event.warnings == [warning]
    assert summary.warnings[doc] == [warning]
    assert doc in summary.converted


def test_second_reader_failure_is_a_warning(corpus: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # No hay un PDF fiable que PyMuPDF lea y pypdf no: se hace fallar a pypdf, como un PDF que no sabe abrir.
    def broken_reader(path: str) -> None:
        raise PdfReadError("EOF marker not found")

    monkeypatch.setattr("rag.conversion.second_reader.PdfReader", broken_reader)

    summary = run(corpus, tmp_path)

    event = document_event(LAW_DOC)
    assert summary.warnings[LAW_DOC] == ["el segundo lector falló: EOF marker not found"]
    assert event.warnings == summary.warnings[LAW_DOC]
    assert (event.missing_words, event.added_words) == (0, 0)
    assert len(summary.converted) == 4
    assert summary.failed == {}


def test_tabiji_folder_and_hidden_files_are_skipped(corpus: Path, tmp_path: Path) -> None:
    add_source(corpus, "general/tabiji/destinations.parquet", b"PAR1 registros", folder="general")
    (corpus / "leyes" / ".gitkeep").write_bytes(b"")

    summary = run(corpus, tmp_path)

    assert not (tmp_path / "markdown" / "general").exists()
    assert not list((tmp_path / "markdown").rglob(".gitkeep*"))
    assert summary.failed == {}
    assert len(summary.converted) == 4


@pytest.mark.parametrize("reason", ["not_in_sources", "sha256_mismatch"])
def test_unlisted_or_changed_original_is_not_converted(corpus: Path, tmp_path: Path, reason: str) -> None:
    doc = "leyes/reglamento_nuevo.pdf"
    content = pdf_bytes(("REGLAMENTO NUEVO\nArtículo 1\nTexto que no se ha comprobado.",))
    if reason == "not_in_sources":
        (corpus / doc).write_bytes(content)
    else:
        add_source(corpus, doc, content, folder="leyes", row_sha256="0" * 64)

    summary = run(corpus, tmp_path)

    event = document_event(doc)
    assert summary.failed[doc].split(":", 1)[0] == reason
    assert (event.status, event.error_type) == (Status.rejected, reason)
    assert not (tmp_path / "markdown" / doc).with_suffix(".md").exists()
    assert len(summary.converted) == 4


def test_document_that_now_fails_leaves_no_old_markdown(corpus: Path, tmp_path: Path) -> None:
    run(corpus, tmp_path)
    old_markdown = (tmp_path / "markdown" / LAW_DOC).with_suffix(".md")
    assert old_markdown.exists()
    (corpus / LAW_DOC).write_bytes(pdf_bytes(("Otra versión descargada sin actualizar SOURCES.md.",)))

    summary = run(corpus, tmp_path)

    assert summary.failed[LAW_DOC].split(":", 1)[0] == "sha256_mismatch"
    assert not old_markdown.exists()


def test_failed_write_leaves_no_truncated_markdown(
    corpus: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    write_bytes = Path.write_bytes

    def disk_full(path: Path, data: bytes) -> int:
        write_bytes(path, data[: len(data) // 2])
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(Path, "write_bytes", disk_full)

    with pytest.raises(OSError, match="No space left"):
        run(corpus, tmp_path)

    assert list((tmp_path / "markdown").rglob("*.md")) == []


@pytest.mark.parametrize(
    ("doc", "content", "folder"),
    [
        ("leyes/ley_rota.pdf", b"%PDF-1.4\nesto no es un PDF", "leyes"),
        ("salud/pagina_sin_main.html", b"<html><body><nav>Inicio</nav><p>Sin main</p></body></html>", "salud"),
    ],
)
def test_unreadable_document_fails_without_partial_markdown(
    corpus: Path, tmp_path: Path, doc: str, content: bytes, folder: str
) -> None:
    add_source(corpus, doc, content, folder=folder)

    summary = run(corpus, tmp_path)

    event = document_event(doc)
    reason, detail = summary.failed[doc].split(":", 1)
    assert reason == "unreadable"
    assert detail.strip()
    assert (event.status, event.error_type) == (Status.error, "unreadable")
    assert not (tmp_path / "markdown" / doc).with_suffix(".md").exists()
    assert len(summary.converted) == 4


def test_ocr_pdf_without_saved_reading_fails(corpus: Path, tmp_path: Path) -> None:
    doc = "salud/otra_guia.pdf"
    add_source(corpus, doc, pdf_bytes(("Guía con una capa de texto que no se debe usar en su lugar.",)), folder="salud")

    summary = convert_corpus(
        corpus,
        tmp_path / "markdown",
        readings_dir=tmp_path / READINGS_DIR,
        ocr_documents=frozenset({OCR_DOC, doc}),
    )

    event = document_event(doc)
    reason, detail = summary.failed[doc].split(":", 1)
    assert reason == "missing_reading"
    assert "otra_guia.json" in detail
    assert "TRAVEL-016" in detail
    assert (event.status, event.error_type) == (Status.rejected, "missing_reading")
    assert not (tmp_path / "markdown" / doc).with_suffix(".md").exists()


def test_saved_reading_is_found_by_corpus_path(corpus: Path, tmp_path: Path) -> None:
    texts = {"salud/guia.pdf": "Guía de salud: vacunas al día.", "seguridad/guia.pdf": "Guía de seguridad: zonas."}
    for doc, text in texts.items():
        add_source(corpus, doc, pdf_bytes((text,)), folder=doc.split("/")[0])
        page = OCR_READING["paginas"][0] | {"capa_texto": text, "vl": {"markdown": text, "segundos": 1.0}}
        write_reading(tmp_path / READINGS_DIR, doc, OCR_READING | {"pdf": "guia.pdf", "paginas": [page]})

    summary = convert_corpus(
        corpus,
        tmp_path / "markdown",
        readings_dir=tmp_path / READINGS_DIR,
        ocr_documents=frozenset({OCR_DOC, *texts}),
    )

    assert summary.failed == {}
    for doc, text in texts.items():
        _, body = split_front_matter((tmp_path / "markdown" / doc).with_suffix(".md").read_bytes())
        assert pages_of(body.decode("utf-8")) == {1: text + "\n"}


def test_saved_reading_missing_pages_fails(corpus: Path, tmp_path: Path) -> None:
    doc = "salud/guia_larga.pdf"
    pages = ("Página 1 de la guía, con su capa de texto.", "Página 2 que la lectura no tiene.", "Página 3, tampoco.")
    add_source(corpus, doc, pdf_bytes(pages), folder="salud")
    page = OCR_READING["paginas"][0] | {"capa_texto": pages[0], "vl": {"markdown": pages[0], "segundos": 1.0}}
    write_reading(tmp_path / READINGS_DIR, doc, OCR_READING | {"pdf": "guia_larga.pdf", "paginas": [page]})

    summary = convert_corpus(
        corpus, tmp_path / "markdown", readings_dir=tmp_path / READINGS_DIR, ocr_documents=frozenset({OCR_DOC, doc})
    )

    event = document_event(doc)
    reason, detail = summary.failed[doc].split(":", 1)
    assert reason == "incomplete_reading"
    assert "faltan las páginas 2, 3 de 3" in detail
    assert (event.status, event.error_type) == (Status.rejected, "incomplete_reading")
    assert not (tmp_path / "markdown" / doc).with_suffix(".md").exists()
    assert len(summary.converted) == 4


def test_command_converts_corpus_without_ocr(corpus: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    output = tmp_path / "markdown"

    main(["--corpus", str(corpus), "--out", str(output), "--readings", str(tmp_path / READINGS_DIR)])

    converted = sorted(path.relative_to(output).as_posix() for path in output.rglob("*.md"))
    assert converted == sorted(
        Path(doc).with_suffix(".md").as_posix() for doc in (COMPANY_DOC, LAW_DOC, HTML_DOC, OCR_DOC)
    )
    assert "4 convertidos, 0 fallidos" in capsys.readouterr().out


def test_html_images_become_comments(corpus: Path, tmp_path: Path) -> None:
    doc = "seguridad/exteriores/exteriores_francia.html"
    html = (
        '<html><body><main><p>Registro de viajeros <a href="https://registro.example">web'
        '<img alt="Se abre en ventana nueva" src="/icons/external.svg"></a></p></main></body></html>'
    )
    add_source(corpus, doc, html.encode("utf-8"), folder="seguridad")

    summary = run(corpus, tmp_path)

    _, body = split_front_matter((tmp_path / "markdown" / doc).with_suffix(".md").read_bytes())
    event = document_event(doc)
    assert "<!-- imagen: Se abre en ventana nueva (/icons/external.svg) -->" in body.decode("utf-8")
    assert event.added_words == 0
    # El aviso de convert_docs.py, y ningún OMITIDO?/AÑADIDO?.
    assert summary.warnings[doc] == [
        "1 imagen(es) referenciadas: quedan como comentario <!-- imagen … --> (no se lee su texto)"
    ]
