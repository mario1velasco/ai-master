"""Corregir una búsqueda: ¿en qué puesto sale la fuente esperada?

Como `coincide` y `posicion` de `07_llm_open_source/clase_03/DropLab_sesion_3/practica/sesion_2/14_evaluar_rag.py`.
Desvíos:
- En clase la ficha guarda solo el nombre del archivo (`fuente`); aquí `source` lleva la carpeta del corpus
  (`leyes/….pdf`), así que se compara su nombre. En el índice no hay dos documentos con el mismo nombre.
- Además de «archivo» y «archivo#página», «archivo#texto»: el pasaje tiene que contener esa frase en su cita o en su
  texto. En los documentos sin páginas, «archivo» acepta cualquier sección; una frase no depende del troceo
  (TRAVEL-022).
"""

from pathlib import Path

from contracts.rag import RagHit
from evaluation import normalize


def comparable(text: str) -> str:
    """El texto para comparar frases: sin tildes ni mayúsculas (`normalize` del tema 9) y con los espacios y saltos de
    línea juntados en un espacio (una tabla o un PDF parten las frases en varias líneas)."""
    return " ".join(normalize(text).split())


def matches(hit: RagHit, source: str) -> bool:
    """¿El pasaje es de la fuente esperada? `source` es «archivo» (cualquier parte), «archivo#página» (un pasaje que
    abarca esa página: desde TRAVEL-022 un trozo puede ir de una página a otra) o «archivo#texto» (un pasaje cuya
    cita o cuyo texto contiene esa frase)."""
    file_name, _, detail = source.partition("#")
    if Path(hit.source).name != file_name:
        return False
    if not detail:
        return True
    if detail.isdigit():
        return hit.page is not None and hit.page <= int(detail) <= (hit.last_page or hit.page)
    return comparable(detail) in comparable(f"{hit.citation}\n{hit.text}")


def rank_of(hits: list[RagHit], sources: list[str]) -> int | None:
    """El puesto (desde 1) del primer pasaje de alguna de las fuentes esperadas; None si no sale."""
    for rank, hit in enumerate(hits, start=1):
        if any(matches(hit, source) for source in sources):
            return rank
    return None
