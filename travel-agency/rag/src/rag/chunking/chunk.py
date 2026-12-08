"""El troceo: junta los fragmentos del Markdown (`markdown.py`) y de tabiji (`tabiji.py`) en `rag/chunks/chunks.jsonl`.

Copia de `construir()` y `main()` de `10_corpus.py` del tema 7 S2: la cita, la regla «sustituye a», los ids por
posición y el texto indexado; un fragmento por línea del JSONL.
"""

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from rag.chunking.common import CHUNK_OVERLAP, CHUNK_SIZE
from rag.chunking.markdown import read_document
from rag.chunking.markdown_card import read_markdown
from rag.chunking.tabiji import read_tabiji
from rag.utils import write_chunks


@dataclass(slots=True)
class ChunkingSummary:
    """Cuántos documentos del Markdown se han troceado y cuántos fragmentos han dado (`chunks`), y cuántos fragmentos
    han salido de tabiji (`tabiji_chunks`)."""

    documents: int
    chunks: int
    tabiji_chunks: int = 0


def where(f: dict[str, Any]) -> str:
    """Dónde está el fragmento dentro de su documento (`cita` de clase): el sitio corto donde empieza («art. 161»,
    «Cancelaciones y cambios › ¿…?») y, en un PDF, sus páginas («pág. 15» o «págs. 15–16»). tabiji: su sección."""
    place = f.get("citation_section", f["section"])
    first, last = f["page"], f.get("last_page") or f["page"]
    pages = "" if not first else f"pág. {first}" if last == first else f"págs. {first}–{last}"
    return " · ".join(part for part in (place, pages) if part)


def check_chunking(chunk_size: int, chunk_overlap: int) -> None:
    """Un tamaño o un solape imposibles paran antes de leer nada (así `chunks.jsonl` no cambia)."""
    if chunk_size <= 0:
        raise SystemExit(f"--chunk-size tiene que ser mayor que 0 (es {chunk_size})")
    if not 0 <= chunk_overlap < chunk_size:
        raise SystemExit(
            f"--chunk-overlap tiene que ser 0 o más y menor que --chunk-size ({chunk_overlap} con {chunk_size})"
        )


def build(
    markdown_dir: Path | None,
    tabiji_dir: Path | None,
    chunk_size: int,
    chunk_overlap: int,
) -> tuple[list[dict[str, Any]], ChunkingSummary]:
    """Los fragmentos de todo el corpus, con su ficha (`construir()` de clase): el Markdown y, detrás, tabiji (como la
    llamada detrás de los documentos en clase). `None` deja fuera esa parte (`--only` del comando). El Markdown se
    trocea con `chunk_size` caracteres y `chunk_overlap` de solape (TRAVEL-022)."""
    check_chunking(chunk_size, chunk_overlap)
    frags: list[dict[str, Any]] = []
    paths: list[Path] = []
    if markdown_dir is not None:
        paths = sorted(markdown_dir.rglob("*.md"))
        # Como `11_indice.py` cuando falta su entrada: se para antes de escribir nada.
        if not paths:
            raise SystemExit(f"Falta el Markdown en {markdown_dir}: ejecuta antes python -m rag.conversion")
    for path in paths:
        try:
            frags += read_document(*read_markdown(path), chunk_size=chunk_size, chunk_overlap=chunk_overlap)
        except ValueError as exc:
            raise SystemExit(f"{path}: {exc}: vuelve a convertirlo (python -m rag.conversion)") from exc
    summary = ChunkingSummary(documents=len(paths), chunks=len(frags))
    if tabiji_dir is not None:
        tabiji = read_tabiji(tabiji_dir)
        frags += tabiji
        summary.tabiji_chunks = len(tabiji)
    # La cita se prepara antes de relacionar versiones, para conservar la fuente explícita de la inferencia.
    for f in frags:
        f["citation"] = " · ".join(part for part in (Path(f["source"]).name, where(f)) if part)
    # Regla literal de clase: buscar «sustituye a CÓDIGO». No valida firma, autoridad ni fecha.
    replacements = {}
    # Solo la dice un documento con código (en `empresa/`): una ley o una web que «sustituye a las…» no cuenta.
    for f in (f for f in frags if f["code"]):
        for m in re.finditer(r"sustituye a ([A-Z0-9-]+)", f["text"], re.IGNORECASE):
            replacements[m[1]] = {"by": f["code"], "evidence": f["citation"], "mention": m[0]}
    for f in frags:
        relation = replacements.get(f["code"])
        if relation and f["code"] != relation["by"]:
            if f["status"] != "sustituido":
                f["document_status"] = f["status"]  # lo que decía el propio documento (p. ej. «vigente»)
            f["status"] = "sustituido"
            f["superseded_by"] = relation["by"]
            f["superseded_evidence"] = relation["evidence"]
            f["superseded_mention"] = relation["mention"]
    for i, f in enumerate(frags):
        f["id"] = i
        # El texto que se indexa: cabecera de contexto + contenido (así el fragmento se entiende aunque llegue solo). La
        # cabecera es el título del documento y el sitio donde empieza el trozo (TRAVEL-022): sin sitio, solo el título.
        card = f" ({f['key']}, {f['status']}, {f['valid_from']})" if f["code"] else ""
        place = f" · {f['section']}" if f["section"] else ""
        f["indexed_text"] = f"{f['title']}{card}{place}\n{f['text']}"
    return frags, summary


def chunk_corpus(
    markdown_dir: Path | None,
    chunks_file: Path,
    tabiji_dir: Path | None = None,
    chunk_size: int = CHUNK_SIZE,
    chunk_overlap: int = CHUNK_OVERLAP,
) -> ChunkingSummary:
    """Trocea todo `markdown_dir` (y tabiji, si se le da su carpeta) y escribe un fragmento por línea en `chunks_file`
    (`main()` de 10_corpus.py)."""
    frags, summary = build(markdown_dir, tabiji_dir, chunk_size, chunk_overlap)
    write_chunks(chunks_file, frags)  # vía `.tmp`, como el Markdown de la conversión (TRAVEL-015)
    return summary
