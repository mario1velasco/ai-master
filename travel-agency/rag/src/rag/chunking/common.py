"""Lo que comparten los lectores del troceo (TRAVEL-017 y TRAVEL-018): el tamaño de un fragmento y cómo se parte
lo que pasa de él (`partir()` de `10_corpus.py` del tema 7 S2), y los campos de la ficha de `empresa/`.
"""

import re

# Lo que la cabecera de `empresa/` añade a la ficha: fuera de `empresa/` van vacíos.
COMPANY_FIELDS = ("code", "version", "valid_from", "owner", "key", "status")
# El público de las fuentes de fuera de `empresa/` (leyes, salud, seguridad, tabiji): las puede ver el cliente
# (TRAVEL-019; `PROYECTO.md` §9: `search_documents` solo sobre «Público: cliente»).
PUBLIC_AUDIENCE = "cliente"
# Una sección o página más larga se empaqueta por líneas; no parte una línea larga (MAX_PALABRAS de 10_corpus.py).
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
