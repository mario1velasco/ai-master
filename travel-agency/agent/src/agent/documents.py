"""Los pasajes de los documentos tal como los lee el modelo (TRAVEL-021).

Como `contexto()` de `07_llm_open_source/clase_03/DropLab_sesion_3/practica/sesion_2/13_preguntar_documentos.py`:
cada pasaje numerado `[F#]`, con una cabecera (cita, título y, en los documentos de `empresa/`, código, estado y
fecha) y debajo su texto, separados por una línea en blanco. Si el documento está sustituido, la cabecera lo dice y
nombra el que lo sustituye; ese llega detrás, porque `rag.search()` lo añade (`vigentes=True` de `12_buscar.py`).
Desvíos: un pasaje sin código (leyes, salud, tabiji) no lleva código, estado ni fecha, que solo tienen los documentos
propios; y «no describe lo vigente» en vez de «no describe lo que se aplicó» (aquí son políticas, no hechos).
"""

import re
from collections.abc import Callable

from contracts.agent import Source, SourceType
from contracts.rag import RagHit
from rag.retrieval.lexical import normalize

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


def passages_for_model(
    hits: list[RagHit], first_number: int = 1, mark_untrusted: Callable[[str], str] | None = None
) -> str:
    """Los pasajes numerados desde `[F{first_number}]`, cada uno con su cabecera y su texto (`contexto()` de clase).
    Con `mark_untrusted` (los guardarraíles), el texto de los pasajes de terceros (`trusted: false`) llega marcado.

    Desvío: en clase hay una búsqueda por pregunta y siempre se empieza en `[F1]`; aquí el modelo puede buscar varias
    veces en el turno y cada cita tiene que señalar un solo pasaje, así que la numeración sigue.
    """

    def text(hit: RagHit) -> str:
        return mark_untrusted(hit.text) if mark_untrusted is not None and not hit.trusted else hit.text

    return "\n\n".join(f"{passage_header(number, hit)}\n{text(hit)}" for number, hit in enumerate(hits, first_number))


def cited_passages(answer: str, numbered: dict[int, RagHit]) -> list[RagHit]:
    """Los pasajes que cita la respuesta, una vez cada uno y en el orden de su primera cita (`citados` de
    `verificar()` de clase). Una cita a un número que no existe no es de ningún pasaje."""
    cited: list[RagHit] = []
    for number in (int(n) for n in CITATION.findall(answer)):
        hit = numbered.get(number)
        if hit is not None and hit not in cited:
            cited.append(hit)
    return cited


# Una frase acaba en `.`, `!` o `?` y la siguiente empieza en mayúscula, `¿`, `¡` o `«` (`frases()` de clase)
SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-ZÁÉÍÓÚ¿¡«])")
# Las frases que dicen que algo no consta no necesitan cita (en minúsculas y sin acentos, como `normalizar`)
NOT_FOUND = ("no consta", "no se dispone", "faltaria", "falta", "no hay")
# Las palabras con las que la respuesta dice que un documento ya no vale (las de `verificar()` de clase)
SAYS_SUPERSEDED = ("borrador", "sustitu", "propuesta")
# Una cifra, con sus separadores: `14`, `9:00`, `261/2004`, `1.500` (como en `verificar()` de clase)
NUMBER = re.compile(r"\d+(?:[.,:/]\d+)*")


def sentences(text: str) -> list[str]:
    """Las frases de un texto (`frases()` de `13_preguntar_documentos.py`)."""
    return [s.strip() for s in SENTENCE_END.split(text) if s.strip()]


def verify(answer: str, numbered: dict[int, RagHit], question: str) -> list[str]:
    """Los avisos de la respuesta (`verificar()` de clase): avisan, no cambian el texto.

    - Una cita a un número que el modelo no recibió en el turno: «cita inexistente [F7]».
    - Una frase sin ninguna cita válida que no dice que algo no consta: «frase sin cita: «…»».
    - Una cifra de una frase que no está ni en los pasajes que cita (texto y título) ni en la pregunta:
      ««14» no aparece en [F2]».
    - Cita un documento sustituido y la respuesta no lo dice: «cita un documento sustituido sin decir que está
      sustituido».
    """
    warnings = [f"cita inexistente [F{n}]" for n in (int(n) for n in CITATION.findall(answer)) if n not in numbered]
    for sentence in sentences(answer):
        cited = [int(n) for n in CITATION.findall(sentence) if int(n) in numbered]
        if not cited:
            if not any(x in normalize(sentence) for x in NOT_FOUND):
                warnings.append(f"frase sin cita: «{sentence[:60]}…»")
            continue
        cited_text = normalize(" ".join(numbered[n].text + " " + numbered[n].title for n in cited))
        without_citations = CITATION.sub(" ", sentence)  # los números de las citas no cuentan
        for number in NUMBER.findall(without_citations):
            if not all(digits in cited_text or digits in question for digits in re.findall(r"\d+", number)):
                warnings.append(f"«{number}» no aparece en {', '.join(f'[F{n}]' for n in cited)}")
    if any(hit.superseded_by for hit in cited_passages(answer, numbered)):
        if not any(x in normalize(answer) for x in SAYS_SUPERSEDED):
            warnings.append("cita un documento sustituido sin decir que está sustituido")
    return warnings


def document_source(hit: RagHit) -> Source:
    """La fuente de un pasaje citado: su cita, su archivo y las páginas que abarca (la tabla «LAS FUENTES» de
    `13_preguntar_documentos.py`, que pone el código y no el modelo)."""
    pages = list(range(hit.page, (hit.last_page or hit.page) + 1)) if hit.page else []
    return Source(type=SourceType.document, citation=hit.citation, file=hit.source, pages=pages)
