import json
from collections.abc import Generator, Iterator
from pathlib import Path

import duckdb
import httpx
import pytest
from fake_ollama_server import FakeOllamaServer
from rag_index import CHUNKS, FakeCrossEncoder, FakeEncoder

from database.seed import FIXTURES_DIR
from database.semantic_layer import open_db
from rag.indexing import build_index
from telemetry import close_log_files, configure, get_config


@pytest.fixture(scope="session")
def con() -> Generator[duckdb.DuckDBPyConnection]:
    """La capa semántica sobre las filas a mano (`fixtures/`), una vez para todos los tests: cifras conocidas."""
    connection = open_db(FIXTURES_DIR)
    yield connection
    connection.close()


@pytest.fixture(scope="session", autouse=True)
def session_schema_cache(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Path]:
    """Los esquemas guardados van a una carpeta temporal de la sesión: nunca al repo, y se generan una vez."""
    with pytest.MonkeyPatch.context() as mp:
        path = tmp_path_factory.mktemp("schema_cache")
        mp.setattr("database.schema.SCHEMA_CACHE_DIR", path)
        yield path


@pytest.fixture(autouse=True)
def log_dir(tmp_path: Path) -> Iterator[Path]:
    """Cada test escribe su telemetría en su carpeta temporal, en modo estricto (como en `text2sql/tests`)."""
    previous = get_config()
    configure(log_dir=tmp_path, environment="test", strict=True)
    yield tmp_path
    close_log_files()
    configure(log_dir=previous.log_dir, environment=previous.environment, strict=previous.strict)


@pytest.fixture
def ollama(monkeypatch: pytest.MonkeyPatch) -> FakeOllamaServer:
    """Sustituye la red hacia Ollama (httpx del agente, requests de text2sql) y fija la configuración."""
    fake = FakeOllamaServer()
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", fake.handle_request)
    monkeypatch.setattr("requests.post", fake.post)
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://localhost:11434")
    monkeypatch.setenv("AGENT_MODEL", "qwen3:4b-instruct")
    monkeypatch.setenv("TEXT2SQL_MODEL", "qwen3:4b-instruct")
    monkeypatch.setenv("OLLAMA_NUM_CTX", "8192")
    monkeypatch.setenv("OLLAMA_KEEP_ALIVE", "30m")
    return fake


@pytest.fixture
def rag_index(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """El índice pequeño de `rag_index.py` en una carpeta temporal, con bge-m3 y el reranker falsos (TRAVEL-021).

    `search_documents` lo busca en `agent.tools.INDEX_DIR`, como los tests de `rag.evaluation` cambian el suyo.
    Devuelve los rerankers que se pidieron cargar, en orden: así se ve con cuál buscó el agente.
    """
    monkeypatch.setattr("rag.embeddings.load_model", FakeEncoder)
    loaded: list[str] = []

    def load_reranker(name: str) -> FakeCrossEncoder:
        loaded.append(name)
        return FakeCrossEncoder()

    monkeypatch.setattr("rag.retrieval.rerank.load_model", load_reranker)
    chunks_file = tmp_path / "chunks.jsonl"
    chunks_file.write_text("".join(json.dumps(c, ensure_ascii=False) + "\n" for c in CHUNKS), encoding="utf-8")
    index_dir = tmp_path / "index"
    build_index(chunks_file, index_dir)
    monkeypatch.setattr("agent.tools.INDEX_DIR", index_dir)
    return loaded
