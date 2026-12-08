"""Lo que comparten los lectores del troceo (TRAVEL-017, TRAVEL-018 y TRAVEL-022): el tamaño de un fragmento y cómo
se parte lo que pasa de él (`partir()` de `10_corpus.py` del tema 7 S2), los campos de la ficha de `empresa/` y
cómo se apunta el sitio donde empieza cada trozo (`Places`, que usan `markdown.py` y `markdown_laws.py`).
"""

import re

# Lo que la cabecera de `empresa/` añade a la ficha: fuera de `empresa/` van vacíos.
COMPANY_FIELDS = ("code", "version", "valid_from", "owner", "key", "status")
# El público de las fuentes de fuera de `empresa/` (leyes, salud, seguridad, tabiji): las puede ver el cliente
# (TRAVEL-019; `PROYECTO.md` §9: `search_documents` solo sobre «Público: cliente»).
PUBLIC_AUDIENCE = "cliente"
# El troceo de los Markdown (TRAVEL-022): caracteres por trozo y solape, como `fragmentar` de rag-tenerife (allí,
# 900/150). 1500/200, elegido con Horizon tras medir también 2000/300 y el troceo por secciones (D15 de
# `resultados_analisis.md`). Se cambian con `--chunk-size` y `--chunk-overlap` para comparar troceos.
CHUNK_SIZE = 1500
CHUNK_OVERLAP = 200
# Un apartado de tabiji más largo se empaqueta por líneas; no parte una línea larga (MAX_PALABRAS de 10_corpus.py).
MAX_WORDS = 320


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


# El sitio donde empieza cada trozo (TRAVEL-022): una lista de (posición en el texto, etiqueta, sitio de la cita).
Places = list[tuple[int, str, str]]


def line_offsets(text: str) -> list[tuple[int, str]]:
    """Cada línea del texto con la posición donde empieza."""
    offsets, position = [], 0
    for line in text.split("\n"):
        offsets.append((position, line))
        position += len(line) + 1
    return offsets
