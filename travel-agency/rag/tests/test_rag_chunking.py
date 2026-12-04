"""TRAVEL-017: trocear el Markdown de la fase 4 en fragmentos con su ficha (como `10_corpus.py` del tema 7 S2)."""

import json
from pathlib import Path
from typing import Any

import pytest
from chunking_markdown import DOCUMENTS, build_markdown

from rag.chunking.__main__ import main

FIELDS = {
    "id",
    "source",
    "folder",
    "title",
    "url",
    "license",
    "official",
    "section",
    "page",
    "reviewed",
    "citation",
    "text",
    "indexed_text",
}


@pytest.fixture
def markdown(tmp_path: Path) -> Path:
    """Un `markdown/` pequeño con la forma del de la fase 4."""
    return build_markdown(tmp_path / "markdown")


@pytest.fixture
def chunks_file(tmp_path: Path) -> Path:
    return tmp_path / "chunks" / "chunks.jsonl"


def read_chunks(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_command_chunks_every_document_into_jsonl(
    markdown: Path, chunks_file: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    main(["--markdown", str(markdown), "--out", str(chunks_file)])

    chunks = read_chunks(chunks_file)
    assert chunks
    assert all(FIELDS <= chunk.keys() for chunk in chunks)
    assert {chunk["source"] for chunk in chunks} == {metadata["source"] for metadata, _ in DOCUMENTS.values()}
    assert f"3 documentos, {len(chunks)} fragmentos" in capsys.readouterr().out
