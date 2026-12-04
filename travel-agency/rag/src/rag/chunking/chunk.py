"""Del Markdown de la fase 4 (`rag/markdown/`) a fragmentos con su ficha (`rag/chunks/chunks.jsonl`).

Copia de `10_corpus.py` del tema 7 S2 (`leer_md`, `leer_pdf`, `partir`, `construir`): el corpus se lee entero, se
trocea y cada fragmento sale con su ficha, un fragmento por línea del JSONL.
"""

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

# Una sección o página más larga se empaqueta por líneas; no parte una línea larga (MAX_PALABRAS de 10_corpus.py).
MAX_WORDS = 320
# La marca de página que escribe la conversión (TRAVEL-015): `<!-- página 34 -->` o con su nota de lectura.
PAGE_MARKER = re.compile(r"^<!-- página (\d+)[^>]*-->\n", re.MULTILINE)


@dataclass(slots=True)
class ChunkingSummary:
    """Cuántos documentos se han troceado y cuántos fragmentos han salido."""

    documents: int
    chunks: int


def word_count(text: str) -> int:
    return len(text.split())


def split_long(text: str) -> list[str]:
    """Empaqueta líneas en bloques hasta MAX_WORDS; no tokeniza frases ni parte una línea individual larga
    (`partir()` de 10_corpus.py)."""
    if word_count(text) <= MAX_WORDS:
        return [text]
    pieces, current = [], ""
    for line in re.split(r"\n(?=\S)", text):
        if current and word_count(current) + word_count(line) > MAX_WORDS:
            pieces.append(current.strip())
            current = ""
        current += line + "\n"
    if current.strip():
        pieces.append(current.strip())
    return pieces


def read_markdown(path: Path) -> tuple[dict[str, Any], str]:
    """El front matter (YAML entre las dos primeras líneas `---`) y el cuerpo de un Markdown de la fase 4."""
    _, head, body = path.read_text(encoding="utf-8").split("---\n", 2)
    return yaml.safe_load(head), body


def document_card(metadata: dict[str, Any]) -> dict[str, Any]:
    """La ficha del documento entero, del front matter: la llevan todos sus fragmentos."""
    return {
        "source": metadata["source"],
        "folder": metadata["folder"],
        "title": metadata["title"],
        "url": metadata.get("url"),
        "license": metadata["license"],
        "official": metadata["official"],
        "reviewed": metadata["reviewed"],
    }


def read_pages(metadata: dict[str, Any], body: str) -> list[dict[str, Any]]:
    """Un PDF ya convertido, página a página (`leer_pdf()` de clase): la página es la unidad y se parte con
    `split_long`. La página sale de la marca `<!-- página N -->` de la conversión."""
    card = document_card(metadata)
    parts = PAGE_MARKER.split(body)
    frags = []
    for n, page in zip(parts[1::2], parts[2::2], strict=True):
        lines = [line.strip() for line in page.splitlines() if line.strip()]
        for j, piece in enumerate(split_long("\n".join(lines))):
            frags.append({**card, "section": f"({j + 1})" if j else "", "page": int(n), "text": piece})
    return frags


def read_document(metadata: dict[str, Any], body: str) -> list[dict[str, Any]]:
    """Los fragmentos de un documento: por página si es un PDF convertido (lleva `pages`); si no, entero."""
    if "pages" in metadata:
        return read_pages(metadata, body)
    return [{**document_card(metadata), "section": "", "page": None, "text": body.strip()}]


def build(markdown_dir: Path) -> tuple[list[dict[str, Any]], int]:
    """Los fragmentos de todo el corpus, con su ficha (`construir()` de clase), y cuántos documentos hay."""
    paths = sorted(markdown_dir.rglob("*.md"))
    frags: list[dict[str, Any]] = []
    for path in paths:
        frags += read_document(*read_markdown(path))
    for f in frags:
        where = f"pág. {f['page']}" if f["page"] else f["section"]
        f["citation"] = f"{Path(f['source']).name} · {where}"
    for i, f in enumerate(frags):
        f["id"] = i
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
