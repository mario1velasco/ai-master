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
# Dónde empieza una sección: una línea con «# », «## » o «### » (en clase, solo «## »: `re.split(r"\n(?=## )")`).
HEADING_SPLIT = re.compile(r"\n(?=#{1,3} )")
HEADING = re.compile(r"^(#{1,3}) (.+)$")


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


def company_header(body: str) -> dict[str, Any]:
    """Código, versión, vigencia y responsable de la cabecera de un documento de `empresa/` (`leer_md()` de clase):
    las líneas 2 a 4, unidas con « · ». La versión entra en la clave, como «LOG-2026-06 v1.1» de `lectura.py`."""
    header = " · ".join(line for line in body.splitlines()[1:4] if line and not line.startswith("#"))
    code = (re.search(r"Documento ([A-Z0-9-]+)", header) or [None, ""])[1]
    version = (re.search(r"Versión (\d+)", header) or [None, ""])[1]
    valid_from = (re.findall(r"\d{2}/\d{2}/\d{4}", header) or [""])[0]
    owner_match = re.search(r"Responsable: ([^·.]+)", header)  # `(… or [None, ""])[1].strip()` en clase (ty)
    owner = owner_match[1].strip() if owner_match else ""
    return {"code": code, "version": version, "valid_from": valid_from, "owner": owner, "key": f"{code} v{version}"}


def document_card(metadata: dict[str, Any], body: str) -> dict[str, Any]:
    """La ficha del documento entero, del front matter (y, en `empresa/`, de su cabecera): la llevan todos sus
    fragmentos. Los documentos de fuera no tienen código, versión ni responsable: van vacíos."""
    card = {
        "source": metadata["source"],
        "folder": metadata["folder"],
        "title": metadata["title"],
        "url": metadata.get("url"),
        "license": metadata["license"],
        "official": metadata["official"],
        "reviewed": metadata["reviewed"],
    }
    if metadata["folder"] == "empresa":
        return card | company_header(body)
    return card | dict.fromkeys(("code", "version", "valid_from", "owner", "key"))


def read_pages(metadata: dict[str, Any], body: str) -> list[dict[str, Any]]:
    """Un PDF ya convertido, página a página (`leer_pdf()` de clase): la página es la unidad y se parte con
    `split_long`. La página sale de la marca `<!-- página N -->` de la conversión."""
    card = document_card(metadata, body)
    parts = PAGE_MARKER.split(body)
    frags = []
    for n, page in zip(parts[1::2], parts[2::2], strict=True):
        lines = [line.strip() for line in page.splitlines() if line.strip()]
        for j, piece in enumerate(split_long("\n".join(lines))):
            frags.append({**card, "section": f"({j + 1})" if j else "", "page": int(n), "text": piece})
    return frags


def read_sections(metadata: dict[str, Any], body: str) -> list[dict[str, Any]]:
    """Un Markdown (HTML convertido o `empresa/`) por secciones (`leer_md()` de clase).

    Desvío aprobado: clase corta solo en «## »; aquí en «# », «## » y «### », y la sección es la ruta de títulos
    desde el «##» («Francia › Seguridad»): el «#» es el título de la página. Un «####» no corta. Lo que va antes del
    primer «##» es la cabecera, como en clase.
    """
    card = document_card(metadata, body)
    frags = []
    path: list[str] = []
    for sec in HEADING_SPLIT.split(body.strip("\n")):
        lines = sec.splitlines()
        heading = HEADING.match(lines[0])
        if heading:
            level, name = len(heading[1]), heading[2].strip()
            path = path[: level - 2] + [name] if level > 1 else []
            text = "\n".join(lines[1:]).strip()
        else:
            text = sec.strip()
        if not text:
            continue
        section = " › ".join(path) or "Cabecera"
        for j, piece in enumerate(split_long(text)):
            frags.append({**card, "section": section + (f" ({j + 1})" if j else ""), "page": None, "text": piece})
    return frags


def read_document(metadata: dict[str, Any], body: str) -> list[dict[str, Any]]:
    """Los fragmentos de un documento: por página si es un PDF convertido (lleva `pages`); si no, por secciones."""
    if "pages" in metadata:
        return read_pages(metadata, body)
    return read_sections(metadata, body)


def build(markdown_dir: Path) -> tuple[list[dict[str, Any]], int]:
    """Los fragmentos de todo el corpus, con su ficha (`construir()` de clase), y cuántos documentos hay."""
    paths = sorted(markdown_dir.rglob("*.md"))
    frags: list[dict[str, Any]] = []
    for path in paths:
        frags += read_document(*read_markdown(path))
    for f in frags:
        where = f"pág. {f['page']}" if f["page"] else f["section"]
        f["citation"] = f"{Path(f['source']).name} · {where}"
        # El texto que se indexa: cabecera de contexto + contenido (así el fragmento se entiende aunque llegue solo).
        f["indexed_text"] = f"{f['title']} · {where}\n{f['text']}"
    for i, f in enumerate(frags):
        f["id"] = i
    return frags, len(paths)


def chunk_corpus(markdown_dir: Path, chunks_file: Path) -> ChunkingSummary:
    """Trocea todo `markdown_dir` y escribe un fragmento por línea en `chunks_file` (`main()` de 10_corpus.py)."""
    frags, documents = build(markdown_dir)
    chunks_file.parent.mkdir(parents=True, exist_ok=True)
    with chunks_file.open("w", encoding="utf-8") as f:
        for x in frags:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    return ChunkingSummary(documents=documents, chunks=len(frags))
