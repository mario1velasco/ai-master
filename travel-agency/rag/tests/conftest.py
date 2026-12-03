from collections.abc import Iterator
from pathlib import Path

import pytest
from conversion_corpus import build_corpus

from telemetry import close_log_files, configure, get_config


@pytest.fixture
def corpus(tmp_path: Path) -> Path:
    """Un corpus pequeño con la forma de `rag/corpus/`: los originales y su `SOURCES.md`."""
    return build_corpus(tmp_path / "corpus")


@pytest.fixture(autouse=True)
def log_dir(tmp_path: Path) -> Iterator[Path]:
    """Cada test escribe su telemetría en su carpeta temporal, en modo estricto (como en `text2sql/tests`)."""
    previous = get_config()
    configure(log_dir=tmp_path / "logs", environment="test", strict=True)
    yield tmp_path / "logs"
    close_log_files()
    configure(log_dir=previous.log_dir, environment=previous.environment, strict=previous.strict)
