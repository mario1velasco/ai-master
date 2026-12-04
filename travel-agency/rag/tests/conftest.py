from collections.abc import Iterator
from pathlib import Path

import pytest
from chunking_markdown import build_markdown
from conversion_corpus import build_corpus
from retrieval_fixtures import FakeCrossEncoder, FakeEncoder

from telemetry import close_log_files, configure, get_config


@pytest.fixture
def corpus(tmp_path: Path) -> Path:
    """Un corpus pequeño con la forma de `rag/corpus/`: los originales y su `SOURCES.md`."""
    return build_corpus(tmp_path / "corpus")


@pytest.fixture
def markdown(tmp_path: Path) -> Path:
    """Un `markdown/` pequeño con la forma del de la fase 4 (los tests del troceo)."""
    return build_markdown(tmp_path / "markdown")


@pytest.fixture
def chunks_file(tmp_path: Path) -> Path:
    return tmp_path / "chunks" / "chunks.jsonl"


@pytest.fixture(autouse=True)
def log_dir(tmp_path: Path) -> Iterator[Path]:
    """Cada test escribe su telemetría en su carpeta temporal, en modo estricto (como en `text2sql/tests`)."""
    previous = get_config()
    configure(log_dir=tmp_path / "logs", environment="test", strict=True)
    yield tmp_path / "logs"
    close_log_files()
    configure(log_dir=previous.log_dir, environment=previous.environment, strict=previous.strict)


@pytest.fixture
def fake_encoder(monkeypatch: pytest.MonkeyPatch) -> FakeEncoder:
    """bge-m3 falso (TRAVEL-019): se sustituye la función que carga el modelo, donde la busca `rag.embeddings`."""
    encoder = FakeEncoder()
    monkeypatch.setattr("rag.embeddings.load_model", lambda: encoder)
    return encoder


@pytest.fixture
def fake_reranker(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Rerankers falsos (TRAVEL-019); devuelve la lista de los modelos que se pidieron cargar, en orden."""
    loaded: list[str] = []

    def load(name: str) -> FakeCrossEncoder:
        loaded.append(name)
        return FakeCrossEncoder(name)

    monkeypatch.setattr("rag.retrieval.rerank.load_model", load)
    return loaded
