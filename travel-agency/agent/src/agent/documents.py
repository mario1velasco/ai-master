"""Los pasajes de los documentos tal como los lee el modelo (TRAVEL-021).

Como `contexto()` de `07_llm_open_source/clase_03/DropLab_sesion_3/practica/sesion_2/13_preguntar_documentos.py`:
cada pasaje numerado `[F#]`, con una cabecera (cita, título y, en los documentos de `empresa/`, código, estado y
fecha) y debajo su texto, separados por una línea en blanco. Si el documento está sustituido, la cabecera lo dice y
nombra el que lo sustituye; ese llega detrás, porque `rag.search()` lo añade (`vigentes=True` de `12_buscar.py`).
Desvíos: un pasaje sin código (leyes, salud, tabiji) no lleva código, estado ni fecha, que solo tienen los documentos
propios; y «no describe lo vigente» en vez de «no describe lo que se aplicó» (aquí son políticas, no hechos).
"""

import re

from contracts.agent import Source, SourceType
from contracts.rag import RagHit

# Una cita de la respuesta: `[F2]` (el `\\[F(\\d+)\\]` de `verificar()` de clase)
CITATION = re.compile(r"\[F(\d+)\]")


def passage_header(number: int, hit: RagHit) -> str:
    """La cabecera de un pasaje: `[F#] cita · título`, en `empresa/` su código, estado y fecha, y si está sustituido,
    por cuál (`cab` de clase)."""
    header = f"[F{number}] {hit.citation} · {hit.title}"
    if hit.code:
        header += f" ({hit.code}) · estado: {hit.status} · fecha: {hit.valid_from}"
    if hit.superseded_by:
        header += f" · SUSTITUIDO por {hit.superseded_by}: no describe lo vigente"
    return header


def passages_for_model(hits: list[RagHit], first_number: int = 1) -> str:
    """Los pasajes numerados desde `[F{first_number}]`, cada uno con su cabecera y su texto (`contexto()` de clase).

    Desvío: en clase hay una búsqueda por pregunta y siempre se empieza en `[F1]`; aquí el modelo puede buscar varias
    veces en el turno y cada cita tiene que señalar un solo pasaje, así que la numeración sigue.
    """
    return "\n\n".join(f"{passage_header(number, hit)}\n{hit.text}" for number, hit in enumerate(hits, first_number))


def cited_passages(answer: str, numbered: dict[int, RagHit]) -> list[RagHit]:
    """Los pasajes que cita la respuesta, una vez cada uno y en el orden de su primera cita (`citados` de
    `verificar()` de clase). Una cita a un número que no existe no es de ningún pasaje."""
    cited: list[RagHit] = []
    for number in (int(n) for n in CITATION.findall(answer)):
        hit = numbered.get(number)
        if hit is not None and hit not in cited:
            cited.append(hit)
    return cited


def verify(answer: str, numbered: dict[int, RagHit]) -> list[str]:
    """Los avisos de la respuesta (`verificar()` de clase): avisan, no cambian el texto.

    Una cita a un número que el modelo no recibió en el turno: «cita inexistente [F7]».
    """
    return [f"cita inexistente [F{n}]" for n in (int(n) for n in CITATION.findall(answer)) if n not in numbered]


def document_source(hit: RagHit) -> Source:
    """La fuente de un pasaje citado: su cita, su archivo y las páginas que abarca (la tabla «LAS FUENTES» de
    `13_preguntar_documentos.py`, que pone el código y no el modelo)."""
    pages = list(range(hit.page, (hit.last_page or hit.page) + 1)) if hit.page else []
    return Source(type=SourceType.document, citation=hit.citation, file=hit.source, pages=pages)
