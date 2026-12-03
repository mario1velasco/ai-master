from pathlib import Path

import pytest
from conversion_corpus import build_corpus


@pytest.fixture
def corpus(tmp_path: Path) -> Path:
    """Un corpus pequeño con la forma de `rag/corpus/`: los originales y su `SOURCES.md`."""
    return build_corpus(tmp_path / "corpus")
