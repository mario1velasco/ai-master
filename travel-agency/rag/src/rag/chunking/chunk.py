"""Del Markdown de la fase 4 (`rag/markdown/`) a fragmentos con su ficha (`rag/chunks/chunks.jsonl`).

Copia de `10_corpus.py` del tema 7 S2 (`leer_md`, `leer_pdf`, `partir`, `construir`): el corpus se lee entero, se
trocea y cada fragmento sale con su ficha, un fragmento por línea del JSONL.
"""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


@dataclass(slots=True)
class ChunkingSummary:
    """Cuántos documentos se han troceado y cuántos fragmentos han salido."""

    documents: int
    chunks: int


def read_markdown(path: Path) -> tuple[dict[str, Any], str]:
    """El front matter (YAML entre las dos primeras líneas `---`) y el cuerpo de un Markdown de la fase 4."""
    _, head, body = path.read_text(encoding="utf-8").split("---\n", 2)
    return yaml.safe_load(head), body


def build(markdown_dir: Path) -> tuple[list[dict[str, Any]], int]:
    """Los fragmentos de todo el corpus, con su ficha (`construir()` de clase), y cuántos documentos hay."""
    paths = sorted(markdown_dir.rglob("*.md"))
    frags: list[dict[str, Any]] = []
    for path in paths:
        metadata, body = read_markdown(path)
        frags.append(
            {
                "source": metadata["source"],
                "folder": metadata["folder"],
                "title": metadata["title"],
                "url": metadata.get("url"),
                "license": metadata["license"],
                "official": metadata["official"],
                "section": "",
                "page": None,
                "reviewed": metadata["reviewed"],
                "text": body.strip(),
            }
        )
    for i, f in enumerate(frags):
        f["id"] = i
        f["citation"] = Path(f["source"]).name
        f["indexed_text"] = f["text"]
    return frags, len(paths)


def chunk_corpus(markdown_dir: Path, chunks_file: Path) -> ChunkingSummary:
    """Trocea todo `markdown_dir` y escribe un fragmento por línea en `chunks_file` (`main()` de 10_corpus.py)."""
    frags, documents = build(markdown_dir)
    chunks_file.parent.mkdir(parents=True, exist_ok=True)
    with chunks_file.open("w", encoding="utf-8") as f:
        for x in frags:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    return ChunkingSummary(documents=documents, chunks=len(frags))
