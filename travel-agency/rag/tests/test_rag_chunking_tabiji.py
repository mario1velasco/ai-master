"""TRAVEL-018: los fragmentos de tabiji (Parquet) entran en el mismo `chunks.jsonl`, detrás del Markdown.

Los tests del camino feliz leen los Parquet reales de `rag/corpus/general/tabiji/` (están en git, CC BY 4.0, con su
huella en `SOURCES.md`); los de casos raros, Parquet pequeños creados aquí con DuckDB.
"""

import json
from pathlib import Path
from typing import Any

import pytest
from chunking_markdown import build_markdown

from rag.chunking.__main__ import main

TABIJI = Path(__file__).resolve().parents[1] / "corpus" / "general" / "tabiji"


@pytest.fixture
def markdown(tmp_path: Path) -> Path:
    return build_markdown(tmp_path / "markdown")


@pytest.fixture
def chunks_file(tmp_path: Path) -> Path:
    return tmp_path / "chunks" / "chunks.jsonl"


def read_chunks(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def is_tabiji(chunk: dict[str, Any]) -> bool:
    return chunk["source"].startswith("general/tabiji/")


def test_command_appends_tabiji_after_markdown(
    markdown: Path, chunks_file: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    main(["--markdown", str(markdown), "--tabiji", str(TABIJI), "--out", str(chunks_file)])

    chunks = read_chunks(chunks_file)
    from_tabiji = [is_tabiji(chunk) for chunk in chunks]
    # Primero todo el Markdown y detrás tabiji, como la llamada detrás de los documentos en `construir()` de clase.
    assert any(from_tabiji) and from_tabiji == sorted(from_tabiji)
    assert [chunk["id"] for chunk in chunks] == list(range(len(chunks)))
    out = capsys.readouterr().out
    assert f"3 documentos, {from_tabiji.count(False)} fragmentos + tabiji: {from_tabiji.count(True)} fragmentos" in out


@pytest.mark.parametrize("only", ["markdown", "tabiji"])
def test_only_option_chunks_one_part(only: str, markdown: Path, chunks_file: Path) -> None:
    main(["--markdown", str(markdown), "--tabiji", str(TABIJI), "--out", str(chunks_file), "--only", only])

    chunks = read_chunks(chunks_file)
    # Solo esa parte, con sus ids desde 0.
    assert chunks and {is_tabiji(chunk) for chunk in chunks} == {only == "tabiji"}
    assert [chunk["id"] for chunk in chunks] == list(range(len(chunks)))
