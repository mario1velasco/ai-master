"""Los pasajes de los documentos tal como los lee el modelo (TRAVEL-021).

Como `contexto()` de `07_llm_open_source/clase_03/DropLab_sesion_3/practica/sesion_2/13_preguntar_documentos.py`:
cada pasaje numerado `[F#]`, con una cabecera (cita, título y, en los documentos de `empresa/`, código, estado y
fecha) y debajo su texto, separados por una línea en blanco. Si el documento está sustituido, la cabecera lo dice y
nombra el que lo sustituye; ese llega detrás, porque `rag.search()` lo añade (`vigentes=True` de `12_buscar.py`).
Desvíos: un pasaje sin código (leyes, salud, tabiji) no lleva código, estado ni fecha, que solo tienen los documentos
propios; y «no describe lo vigente» en vez de «no describe lo que se aplicó» (aquí son políticas, no hechos).
"""

from contracts.rag import RagHit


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
