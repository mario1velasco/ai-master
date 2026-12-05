"""Tests del índice (TRAVEL-019): `python -m rag.indexing` pasa cada fragmento a vector y lo guarda con su ficha."""

import json
from pathlib import Path

import faiss
import pytest
from retrieval_fixtures import CHUNKS, DIMENSIONS, FakeEncoder, write_chunks

from rag.indexing.__main__ import main


def test_command_indexes_every_chunk(
    tmp_path: Path, fake_encoder: FakeEncoder, capsys: pytest.CaptureFixture[str]
) -> None:
    """AC-1: un vector por fragmento, la ficha al lado y la consola dice cuántos, cuántas dimensiones y cuánto tardó."""
    chunks_file = write_chunks(tmp_path / "chunks" / "chunks.jsonl")
    index_dir = tmp_path / "index"

    main(["--chunks", str(chunks_file), "--out", str(index_dir)])

    index = faiss.read_index(str(index_dir / "index.faiss"))
    assert (index.ntotal, index.d) == (len(CHUNKS), DIMENSIONS)
    saved = [json.loads(line) for line in (index_dir / "chunks.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [c["id"] for c in saved] == [c["id"] for c in CHUNKS]
    assert saved[3]["citation"] == CHUNKS[3]["citation"]
    out = capsys.readouterr().out
    assert f"{len(CHUNKS)} fragmentos × {DIMENSIONS} dimensiones" in out
    assert " s con BAAI/bge-m3" in out


def test_missing_chunks_stops_without_touching_previous_index(tmp_path: Path, fake_encoder: FakeEncoder) -> None:
    """AC-13: sin `chunks.jsonl`, para con un mensaje que nombra el archivo y el comando que lo crea (como
    `cargar_corpus` de `11_indice.py`), y el índice anterior no cambia."""
    chunks_file = write_chunks(tmp_path / "chunks" / "chunks.jsonl")
    index_dir = tmp_path / "index"
    main(["--chunks", str(chunks_file), "--out", str(index_dir)])
    previous_index = {path.name: path.read_bytes() for path in index_dir.iterdir()}
    chunks_file.unlink()

    with pytest.raises(SystemExit) as exit_info:
        main(["--chunks", str(chunks_file), "--out", str(index_dir)])

    message = str(exit_info.value.code)
    assert str(chunks_file) in message
    assert "python -m rag.chunking" in message
    assert {path.name: path.read_bytes() for path in index_dir.iterdir()} == previous_index
