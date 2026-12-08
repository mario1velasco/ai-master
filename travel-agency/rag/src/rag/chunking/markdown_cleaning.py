"""La limpieza del Markdown de la fase 4 (`rag/markdown/`, TRAVEL-017): el texto de cada documento sin el ruido de
página de los PDF ni los restos de página de los HTML.

Copia de `leer_pdf`, `unir_lineas`, `ruido_pdf` y `limpiar` de `10_corpus.py` del tema 7 S2, con las reglas de ruido
y de restos de nuestros documentos.
"""

import re
import unicodedata
from typing import Any

# La marca de página que escribe la conversión (TRAVEL-015): `<!-- página 34 -->` o con su nota de lectura.
PAGE_MARKER = re.compile(r"^<!-- página (\d+)[^>]*-->\n", re.MULTILINE)
# Dónde empieza una sección: una línea con «# », «## » o «### » (en clase, solo «## »: `re.split(r"\n(?=## )")`).
HEADING_SPLIT = re.compile(r"\n(?=#{1,3} )")
HEADING = re.compile(r"^(#{1,3}) (.+)$")
# «pasa-» al final de una línea y «jeros» en la siguiente (la primera regla de `join_hyphens` de second_reader.py,
# de any-to-any; la segunda, que quita el guion de cualquier compuesto, rompería códigos como «POL-CAN-2025-02»).
# Solo entre letras y con la siguiente en minúscula: un código que se corta («POL-CAN-» / «2025-02») no se une.
HYPHEN_BREAK = re.compile(r"([^\W\d_])-\n([a-záéíóúüñç])")

# Ruido de página de nuestros PDF (`DESCARTE` y `ruido_pdf()` de 10_corpus.py llevan las de DropLab).
DOUE = "Diario Oficial de la Unión Europea"
DISCARD = {
    DOUE: "cabecera del DOUE",
    "BOLETÍN OFICIAL DEL ESTADO": "cabecera del BOE",
    "LEGISLACIÓN CONSOLIDADA": "pie del BOE",
    "LA SALUD TAMBIÉN VIAJA": "cabecera lateral de Sanidad",
}
# El resto de la cabecera del DOUE («ES», «L 46/2», «17.2.2004»): solo cerca de la línea del Diario Oficial.
DOUE_PART = re.compile(r"ES|L \d+/\d+|\d{1,2}\.\d{1,2}\.\d{4}")
# Restos de página de los HTML (revisión de la muestra de TRAVEL-015), por sitio: el prefijo de `source`.
# Secciones enteras que no son contenido, por el texto de su título (sin el enlace, si lo lleva).
REMNANT_SECTIONS = {
    "salud/tueuropa_": ("Elegir país",),
    "seguridad/exteriores/": ("Más información",),  # noticias del ministerio
    "seguridad/aesa/": ("¿No encuentras lo que buscas?", "Preguntas frecuentes", "Contacta"),
    "seguridad/easa/": ("You are here",),  # las migas: Home › Domains › …
}
# Desde esta línea hasta el final de su sección, todo es resto («Compartir esta página» y las redes).
REMNANT_TAIL = {"salud/tueuropa_": "Compartir esta página"}
# El texto del botón del acordeón al final de los títulos («¿Quién decide…? Abrir Cerrar»): se quita del título.
HEADING_SUFFIX = {"salud/tueuropa_": " Abrir Cerrar"}
# El icono de enlace externo de Exteriores: se quita el comentario; el enlace y su texto se quedan.
EXTERNAL_ICON = re.compile(r"<!-- imagen: Se abre en ventana nueva[^>]*-->")
LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
EURLEX_CONSOLIDATED = re.compile(r"\d{4}R\d{4} — ES — .+")  # «1997R2027 — ES — 30.05.2002 — 001.001 — 3»


def pdf_noise(lines: list[str], i: int) -> str | None:
    """Líneas que no son contenido: cabeceras, pies y números de página. Devuelve el motivo (`ruido_pdf()` de clase).

    Ojo con limpiar de más: un «ES» suelto puede ser un dato. Solo es cabecera del DOUE si está a dos líneas o menos
    de «Diario Oficial de la Unión Europea»; «Página N» solo es pie si va justo detrás de «LEGISLACIÓN CONSOLIDADA»."""
    line = lines[i]
    if line in DISCARD:
        return DISCARD[line]
    if EURLEX_CONSOLIDATED.fullmatch(line):
        return "pie de EUR-Lex (texto consolidado)"
    if re.fullmatch(r"Página \d+", line) and i and lines[i - 1] == "LEGISLACIÓN CONSOLIDADA":
        return "n.º de página"
    if DOUE_PART.fullmatch(line) and DOUE in lines[max(0, i - 2) : i + 3]:
        return "cabecera del DOUE"
    return None


def clean(lines: list[str]) -> list[tuple[str, str | None]]:
    """Cada línea con su motivo de descarte (None = es contenido) (`limpiar()` de clase)."""
    return [(line, pdf_noise(lines, i)) for i, line in enumerate(lines)]


def join_lines(lines: list[str]) -> list[str]:
    """El PDF corta las frases al final de cada línea: se unen cuando la siguiente sigue la frase
    (`unir_lineas()` de 10_corpus.py)."""
    out: list[str] = []
    for line in lines:
        if out and not out[-1].endswith((".", ":", ";", "?", "!", "»")) and (line[0].islower() or line[0] in "(«"):
            out[-1] += " " + line
        else:
            out.append(line)
    return out


def drop_invisible(text: str) -> str:
    """Quita los caracteres invisibles de formato (categoría Unicode «Cf»: los U+200B de Exteriores dentro de las
    palabras), con el filtro por categoría de `normalizar()` de `12_buscar.py`."""
    return "".join(c for c in text if unicodedata.category(c) != "Cf")


def pdf_line(line: str) -> str:
    """Una línea de un PDF sin espacios a los lados ni caracteres invisibles, antes de buscar el ruido (así una
    cabecera con un U+FEFF también se reconoce). El guion blando (U+00AD) también es «Cf»: al final de la línea
    marca una palabra partida, así que pasa a «-» para que `HYPHEN_BREAK` la una."""
    visible = drop_invisible(line).strip()
    return visible + "-" if visible and line.rstrip().endswith("\u00ad") else visible


def page_lines(page: str) -> list[str]:
    """Las líneas de contenido de una página de un PDF convertido: sin ruido de página, con las palabras partidas con
    guion y las frases cortadas unidas (como `leer_pdf()` de clase, TRAVEL-017)."""
    lines = [line for line in map(pdf_line, page.splitlines()) if line]
    lines = [line for line, reason in clean(lines) if not reason]
    return join_lines(HYPHEN_BREAK.sub(r"\1\2", "\n".join(lines)).splitlines())


def pdf_text(body: str) -> tuple[str, list[tuple[int, int]]]:
    """El texto de un PDF convertido, entero y sin las marcas de página, y dónde empieza cada página en él (posición,
    número). Las páginas se unen con un salto de línea, como el resto de sus líneas: así no cortan el troceo
    (TRAVEL-022), pero cada trozo sabe qué páginas abarca."""
    parts = PAGE_MARKER.split(body)
    # Todo el texto de un PDF convertido va en sus páginas: si falta la marca o hay texto antes, algo se perdería.
    if len(parts) == 1 or drop_invisible(parts[0]).strip():
        raise ValueError("su texto no empieza con la marca <!-- página 1 -->")
    pages, page_starts, position = [], [], 0
    for number, page in zip(parts[1::2], parts[2::2], strict=True):
        lines = page_lines(page)
        if not lines:  # una página sin texto, o solo con ruido, no aporta nada
            continue
        page_starts.append((position, int(number)))
        pages.append("\n".join(lines))
        position += len(pages[-1]) + 1
    return "\n".join(pages), page_starts


def markdown_text(metadata: dict[str, Any], body: str) -> str:
    """El texto de un Markdown (HTML convertido o `empresa/`) sin los restos de página de cada sitio
    (`REMNANT_SECTIONS`, `REMNANT_TAIL`, `EXTERNAL_ICON`, el texto del acordeón en los títulos), con sus títulos
    `#`/`##`/`###` dentro: de ellos sale el sitio de cada trozo. La lista de restos sale de la revisión de la muestra
    de TRAVEL-015; un título de resto se lleva también sus subtítulos."""
    source = metadata["source"]
    remnant_sections = next((v for prefix, v in REMNANT_SECTIONS.items() if source.startswith(prefix)), ())
    remnant_tail = next((v for prefix, v in REMNANT_TAIL.items() if source.startswith(prefix)), None)
    heading_suffix = next((v for prefix, v in HEADING_SUFFIX.items() if source.startswith(prefix)), None)
    kept: list[str] = []
    skip_below: int | None = None  # el nivel de un título de resto: sus subtítulos también son resto
    for sec in HEADING_SPLIT.split(drop_invisible(EXTERNAL_ICON.sub("", body)).strip("\n")):
        lines = sec.splitlines()
        heading = HEADING.match(lines[0]) if lines else None
        if heading:
            level, name = len(heading[1]), heading[2].strip()
            if heading_suffix:
                name = name.removesuffix(heading_suffix)
            if skip_below is not None and level > skip_below:
                continue
            skip_below = None
            if LINK.sub(r"\1", name) in remnant_sections:
                skip_below = level
                continue
            lines = [f"{heading[1]} {name}", *lines[1:]]
        if remnant_tail and remnant_tail in lines:
            lines = lines[: lines.index(remnant_tail)]
        kept.append("\n".join(lines).strip())
    # Cada título con una línea en blanco delante, como en el Markdown: el splitter prefiere cortar ahí («\n\n»).
    return "\n\n".join(part for part in kept if part)
