"""Los pasajes de los documentos tal como los lee el modelo (TRAVEL-021).

Como `contexto()` de `07_llm_open_source/clase_03/DropLab_sesion_3/practica/sesion_2/13_preguntar_documentos.py`:
cada pasaje numerado `[F#]`, con una cabecera (cita, título y, en los documentos de `empresa/`, código, estado y
fecha) y debajo su texto, separados por una línea en blanco. Desvío: un pasaje sin código (leyes, salud, tabiji) no
lleva código, estado ni fecha, que solo tienen los documentos propios.
"""

from contracts.rag import RagHit


def passage_header(number: int, hit: RagHit) -> str:
    """La cabecera de un pasaje: `[F#] cita · título`, y en `empresa/` su código, estado y fecha (`cab` de clase)."""
    header = f"[F{number}] {hit.citation} · {hit.title}"
    if hit.code:
        header += f" ({hit.code}) · estado: {hit.status} · fecha: {hit.valid_from}"
    return header


def passages_for_model(hits: list[RagHit]) -> str:
    """Los pasajes numerados desde `[F1]`, cada uno con su cabecera y su texto (`contexto()` de clase)."""
    return "\n\n".join(f"{passage_header(number, hit)}\n{hit.text}" for number, hit in enumerate(hits, 1))
