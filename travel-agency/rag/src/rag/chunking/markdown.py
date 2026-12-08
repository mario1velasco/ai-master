"""El troceo del Markdown de la fase 4 (`rag/markdown/`, TRAVEL-022): cada documento, ya limpio, se trocea por
caracteres y cada trozo lleva la ficha del documento y el sitio donde empieza.

El troceo es copia de `fragmentar` de rag-tenerife (`RecursiveCharacterTextSplitter`). La ficha sale de
`markdown_card.py`, el texto limpio de `markdown_cleaning.py` y el sitio de las leyes de `markdown_laws.py`.
"""

from bisect import bisect_right
from collections import Counter
from pathlib import Path
from typing import Any

from langchain_text_splitters import RecursiveCharacterTextSplitter

from rag.chunking.common import Places, line_offsets
from rag.chunking.markdown_card import document_card
from rag.chunking.markdown_cleaning import HEADING, markdown_text, pdf_text
from rag.chunking.markdown_laws import LAWS_FOLDER, law_places


def heading_places(text: str) -> Places:
    """En un Markdown con títulos: el sitio es la ruta de títulos desde el «##» («Francia › Seguridad»), como la
    sección de TRAVEL-017. El «#» es el título de la página y cierra la ruta; un «###» sin «##» encima sale solo."""
    places: Places = []
    path: list[tuple[int, str]] = []  # (nivel, título) de cada «##» y «###» abiertos
    for position, line in line_offsets(text):
        if heading := HEADING.match(line):
            level, name = len(heading[1]), heading[2].strip()
            path = [(lv, n) for lv, n in path if lv < level] + [(level, name)] if level > 1 else []
            label = " › ".join(n for _, n in path)
            places.append((position, label, label))
    return places


def part_and_theme_places(text: str) -> Places:
    """En un PDF leído con títulos (Sanidad): el OCR repite el título de la parte («Antes del viaje», «Durante el
    viaje») al principio de cada página. Un título que sale más de una vez es la parte; el último que no se repite es
    el tema: «Antes del viaje · Prevención del DENGUE…» (opción C, decidida con Mario el 2026-12-08)."""
    headings = [(position, HEADING.match(line)) for position, line in line_offsets(text)]
    names = [heading[2].strip() for _, heading in headings if heading]
    repeated = {name for name, times in Counter(names).items() if times > 1}
    places: Places = []
    part = theme = ""
    for position, heading in headings:
        if not heading:
            continue
        name = heading[2].strip()
        if name in repeated:
            part = name
        else:
            theme = name
        places.append((position, " · ".join(x for x in (part, theme) if x), theme or part))
    return places


def place_at(places: Places, position: int) -> tuple[str, str]:
    """La etiqueta y el sitio de la cita en una posición del texto: los del último sitio que empieza antes."""
    index = bisect_right(places, position, key=lambda place: place[0]) - 1
    return (places[index][1], places[index][2]) if index >= 0 else ("", "")


def page_at(page_starts: list[tuple[int, int]], position: int) -> int | None:
    """La página de una posición del texto de un PDF (None si no es un PDF)."""
    index = bisect_right(page_starts, position, key=lambda page_start: page_start[0]) - 1
    return page_starts[index][1] if index >= 0 else None


def read_document(metadata: dict[str, Any], body: str, chunk_size: int, chunk_overlap: int) -> list[dict[str, Any]]:
    """Los trozos de un documento (TRAVEL-022): `RecursiveCharacterTextSplitter(chunk_size, chunk_overlap)` sobre su
    texto entero, como `fragmentar` de rag-tenerife. Desvío: no se trocea página a página; las páginas no cortan,
    pero cada trozo guarda la primera y la última que abarca. Cada trozo lleva la ficha del documento, el sitio donde
    empieza (`section`, para la cabecera indexada) y el sitio corto de la cita (`citation_section`)."""
    card = document_card(metadata, body)
    if "pages" in metadata:
        text, page_starts = pdf_text(body)
        if metadata["folder"] == LAWS_FOLDER:
            places = law_places(text, Path(metadata["source"]).name)
        else:
            places = part_and_theme_places(text)
    else:
        text, page_starts = markdown_text(metadata, body), []
        places = heading_places(text)
    splitter = RecursiveCharacterTextSplitter(chunk_size=chunk_size, chunk_overlap=chunk_overlap, add_start_index=True)
    chunks = []
    for piece in splitter.create_documents([text]):
        start = piece.metadata["start_index"]
        section, citation_section = place_at(places, start)
        chunks.append(
            {
                **card,
                "section": section,
                "citation_section": citation_section,
                "page": page_at(page_starts, start),
                "last_page": page_at(page_starts, start + len(piece.page_content) - 1),
                "text": piece.page_content,
                "chunk_size": chunk_size,
                "chunk_overlap": chunk_overlap,
            }
        )
    return chunks
