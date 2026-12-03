"""Segundo lector: una extracción independiente para avisar de texto perdido (OMITIDO?) o añadido (AÑADIDO?).

Copia de la skill any-to-any (`Skills-mario/any-to-any/scripts/`): las palabras se cuentan como en `_md.py`
(`content_words` para el Markdown, `text_words` para el texto plano) y se comparan como en `compare_second` de
`convert_docs.py`. El segundo lector es el de `second_reader` (pypdf para PDF, BeautifulSoup para HTML); del HTML
se lee solo el `<main>`, lo mismo que se convierte.
"""

import re
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any

from bs4 import BeautifulSoup
from markdown_it import MarkdownIt
from markdown_it.token import Token
from pypdf import PdfReader

WORD = re.compile(r"\w+")
# [ilegible] / [ilegible: motivo] no aportan palabras; [dudoso: texto] aporta «texto» (marcadores de img-to-text)
ILLEGIBLE = re.compile(r"\[ilegible(?::[^\]]*)?\]", re.IGNORECASE)
DOUBTFUL = re.compile(r"\[dudoso:\s*([^\]]*)\]", re.IGNORECASE)
# Ligaduras tipográficas que guardan los PDF («ﬂujo»): son un solo glifo para dos letras, no contenido distinto
LIGATURES = str.maketrans({"ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl", "ﬅ": "st", "ﬆ": "st"})
WORDS_SHOWN = 20


def parser() -> MarkdownIt:
    return MarkdownIt("commonmark").enable("table")


def nfc(s: str) -> str:
    """Normaliza a NFC y deshace las ligaduras tipográficas, para comparar palabras."""
    return unicodedata.normalize("NFC", s).translate(LIGATURES)


def inline_text(token: Token, soft: str = " ") -> str:
    """Texto visible de un bloque inline; `soft` es lo que se pone en cada salto de línea."""
    out = []
    for c in token.children or []:
        if c.type in ("text", "code_inline"):
            out.append(c.content)
        elif c.type in ("softbreak", "hardbreak"):
            out.append(soft)
        elif c.type == "image":
            out.append(c.content)
        elif c.type == "html_inline":
            out.append(" ")  # <br>, comentarios…: separan palabras pero no aportan texto
    return "".join(out)


def visible_blocks(md_text: str, list_numbers: bool = True) -> list[str]:
    """Texto visible del Markdown por bloques, en orden; con list_numbers incluye los números de las listas."""
    blocks: list[str] = []
    stack: list[dict[str, Any]] = []  # contadores de listas ordenadas anidadas
    for t in parser().parse(md_text):
        if t.type == "ordered_list_open":
            stack.append({"n": int(t.attrGet("start") or 1), "ordered": True})
        elif t.type == "bullet_list_open":
            stack.append({"n": 0, "ordered": False})
        elif t.type in ("ordered_list_close", "bullet_list_close"):
            stack.pop()
        elif t.type == "list_item_open" and stack and stack[-1]["ordered"]:
            if list_numbers:
                blocks.append(str(stack[-1]["n"]))
            stack[-1]["n"] += 1
        elif t.type == "inline":
            blocks.append(inline_text(t, soft="\n"))
        elif t.type in ("fence", "code_block"):
            blocks.append(t.content)
    return blocks


def join_hyphens(text: str) -> str:
    """«pala-\\nbra» y «auto-escuela» → una sola palabra, para que unir cortes de línea no cuente como cambio."""
    text = re.sub(r"(\w)[-­][ \t]*\n[ \t]*(\w)", r"\1\2", text)
    return re.sub(r"(\w)[-‐‑](?=\w)", r"\1", text)


def content_words(md_text: str, list_numbers: bool = True) -> list[str]:
    """Palabras de contenido de un .md (sin marcadores [ilegible], con guiones unidos)."""
    md_text = DOUBTFUL.sub(lambda m: m.group(1), ILLEGIBLE.sub(" ", md_text))
    return WORD.findall(nfc(join_hyphens("\n".join(visible_blocks(md_text, list_numbers)))))


def text_words(text: str) -> list[str]:
    """Palabras de un texto plano (mismo criterio que content_words)."""
    return WORD.findall(nfc(join_hyphens(text)))


def second_reader(path: Path) -> str:
    """Extracción independiente: pypdf para PDF; BeautifulSoup sobre el `<main>` para HTML.

    Si falla, devuelve `__ERROR__ <error>` en vez del texto, como `second_reader` de convert_docs.py.
    """
    try:
        if path.suffix.lower() == ".pdf":
            return "\n".join((p.extract_text() or "") for p in PdfReader(str(path)).pages)
        main = BeautifulSoup(path.read_bytes(), "html.parser").find("main")
        if main is None:
            return ""
        for t in main(["script", "style", "noscript", "head"]):
            t.decompose()
        return main.get_text("\n")
    except Exception as e:  # el segundo lector es solo un control: si falla, se avisa y se sigue
        return f"__ERROR__ {e}"


def compare_second(markdown: str, second: str, list_numbers: bool) -> dict[str, Any]:
    """Palabras que faltan en el Markdown (las ve el segundo lector) y que sobran (no las ve)."""
    a, b = Counter(content_words(markdown, list_numbers)), Counter(text_words(second))
    missing = b - a
    extra = a - b
    return {
        "missing": [w for w, _ in missing.most_common(40)],
        "missing_count": sum(missing.values()),
        "extra": [w for w, _ in extra.most_common(40)],
        "extra_count": sum(extra.values()),
    }


def second_reader_warnings(cmp: dict[str, Any]) -> list[str]:
    """Los avisos OMITIDO? / AÑADIDO? de `process_unit` (convert_docs.py)."""
    warnings = []
    if cmp["missing_count"]:
        warnings.append(
            f"OMITIDO? {cmp['missing_count']} palabra(s) del segundo lector no están en el Markdown: "
            + ", ".join(cmp["missing"][:WORDS_SHOWN])
        )
    if cmp["extra_count"]:
        warnings.append(
            f"AÑADIDO? {cmp['extra_count']} palabra(s) del Markdown no las ve el segundo lector: "
            + ", ".join(cmp["extra"][:WORDS_SHOWN])
        )
    return warnings
