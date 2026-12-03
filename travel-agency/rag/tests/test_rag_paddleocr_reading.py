"""TRAVEL-016: leer un PDF con PaddleOCR-VL y guardar la lectura (como `08_leer_documentos.py --guardar`).

PaddleOCR no está en el workspace (va en `.venv-ocr`): los tests cambian `_paddle()` por un PaddleOCR falso que
devuelve un Markdown conocido para cada página.
"""

import re
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from conversion_corpus import OCR_DOC, READINGS_DIR, pdf_bytes

from rag.conversion import paddleocr_reading


class FakePaddleOCRVL:
    """Lo que usa el script de `PaddleOCRVL`: `predict(ruta de la imagen)` con su `markdown["markdown_texts"]`."""

    def __init__(self, **kwargs: Any) -> None:
        self.kwargs = kwargs

    def predict(self, image: str) -> list[SimpleNamespace]:
        n = re.search(r"_p(\d+)\.png$", image)
        assert n, image
        return [SimpleNamespace(markdown={"markdown_texts": f"Texto leído de la página {n[1]}."})]


@pytest.fixture
def paddle(monkeypatch: pytest.MonkeyPatch) -> list[FakePaddleOCRVL]:
    """Cambia PaddleOCR por el falso y devuelve los modelos que se crean (vacío si no se carga ninguno)."""
    models: list[FakePaddleOCRVL] = []

    def paddle_ocr_vl(**kwargs: Any) -> FakePaddleOCRVL:
        models.append(FakePaddleOCRVL(**kwargs))
        return models[-1]

    monkeypatch.setattr(paddleocr_reading, "_paddle", lambda: SimpleNamespace(PaddleOCRVL=paddle_ocr_vl))
    monkeypatch.setattr(paddleocr_reading, "_MODELS", {})
    return models


def read(corpus: Path, tmp_path: Path, document: str, *extra: str) -> None:
    paddleocr_reading.main(
        ["--corpus", str(corpus), "--readings", str(tmp_path / READINGS_DIR), "--document", document, *extra]
    )


def test_pdf_not_matching_sources_is_not_read(corpus: Path, tmp_path: Path, paddle: list[FakePaddleOCRVL]) -> None:
    saved = (tmp_path / READINGS_DIR / OCR_DOC).with_suffix(".json")
    before = saved.read_bytes()
    (corpus / OCR_DOC).write_bytes(pdf_bytes(("Otra guía descargada sin actualizar SOURCES.md.",)))

    with pytest.raises(SystemExit, match="no coincide con la de SOURCES.md"):
        read(corpus, tmp_path, OCR_DOC)

    assert saved.read_bytes() == before
    assert paddle == []
