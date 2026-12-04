"""El lector del Markdown de la fase 4 (`rag/markdown/`), TRAVEL-017: los PDF por página y el resto por secciones.

Copia de `leer_md`, `leer_pdf`, `unir_lineas`, `ruido_pdf`, `limpiar` y `estado_normalizado` de `10_corpus.py` del
tema 7 S2, con las reglas de ruido y de restos de nuestros documentos.
"""

import re
import unicodedata
from pathlib import Path
from typing import Any

import yaml

from rag.chunking.common import COMPANY_FIELDS, PUBLIC_AUDIENCE, split_long, word_count
from rag.conversion.convert import COMPANY_FOLDER

# La cabecera de un Markdown solo es fragmento si tiene contenido propio (en `empresa/`, más que sus líneas de ficha).
MIN_HEADER_WORDS = 25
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
# Lo que no es fiable (`PROYECTO.md` §9): el documento trampa de `empresa/pruebas/`, con una instrucción inyectada.
UNTRUSTED_PREFIX = f"{COMPANY_FOLDER}/pruebas/"
# Lo que `document_card` lee del front matter: sin una de estas claves, el Markdown no vale.
REQUIRED_KEYS = ("source", "folder", "title", "license", "official", "reviewed")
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


def read_markdown(path: Path) -> tuple[dict[str, Any], str]:
    """El front matter (YAML entre las dos primeras líneas `---`) y el cuerpo de un Markdown de la fase 4."""
    # Sin ficha no hay cita: se para nombrando el archivo, antes de escribir nada.
    invalid = f"{path} no tiene un front matter válido: vuelve a convertirlo (python -m rag.conversion)"
    try:
        parts = path.read_text(encoding="utf-8").split("---\n", 2)
        metadata = yaml.safe_load(parts[1]) if len(parts) == 3 and not parts[0] else None
    except (UnicodeDecodeError, yaml.YAMLError) as exc:
        raise SystemExit(f"{invalid} ({type(exc).__name__})") from exc
    if not isinstance(metadata, dict):
        raise SystemExit(invalid)
    if missing := [key for key in REQUIRED_KEYS if key not in metadata]:
        raise SystemExit(f"{invalid} (falta {', '.join(missing)})")
    return metadata, parts[2]


def normalized_status(text: str) -> str:
    """El estado de un documento por las palabras de su cabecera (`estado_normalizado()` de 10_corpus.py)."""
    t = text.lower()
    for key, value in [
        ("sustituido", "sustituido"),
        ("pendiente de aprobación", "borrador"),
        ("borrador", "borrador"),
        ("aprobado", "aprobado"),
        ("vigente", "vigente"),
        ("emitido", "emitido"),
        ("recibido", "recibido"),
        ("consolidado", "consolidado"),
        ("observado", "registro"),
        ("registro", "registro"),
        ("referencia", "referencia"),
        ("pendiente", "pendiente"),
    ]:
        if key in t:
            return value
    return "vigente" if "versión" in t else "sin estado"  # con versión y sin estado: documento en vigor


def company_header(body: str) -> dict[str, Any]:
    """Código, versión, vigencia y responsable de la cabecera de un documento de `empresa/` (`leer_md()` de clase):
    las líneas 2 a 4, unidas con « · ». La versión entra en la clave, como «LOG-2026-06 v1.1» de `lectura.py`."""
    header = " · ".join(line for line in body.splitlines()[1:4] if line and not line.startswith("#"))
    code = (re.search(r"Documento ([A-Z0-9-]+)", header) or [None, ""])[1]
    version = (re.search(r"Versión (\d+)", header) or [None, ""])[1]
    valid_from = (re.findall(r"\d{2}/\d{2}/\d{4}", header) or [""])[0]
    owner_match = re.search(r"Responsable: ([^·.]+)", header)  # `(… or [None, ""])[1].strip()` en clase (ty)
    owner = owner_match[1].strip() if owner_match else ""
    return {
        "code": code,
        "version": version,
        "valid_from": valid_from,
        "owner": owner,
        "key": (f"{code} v{version}" if version else code) or None,  # sin «Documento …», sin clave
        "status": normalized_status(header),
    }


def company_audience(body: str) -> str | None:
    """El público de un documento de `empresa/` («Ámbito: interno · Público: interno»), de las mismas líneas de
    cabecera que `company_header` y con una regex como la de «Responsable» (TRAVEL-019). Sin «Público:», null: no es
    de cliente, así que el filtro de la búsqueda no lo deja pasar."""
    header = " · ".join(line for line in body.splitlines()[1:4] if line and not line.startswith("#"))
    match = re.search(r"Público: (\w+)", header)
    return match[1] if match else None


def document_card(metadata: dict[str, Any], body: str) -> dict[str, Any]:
    """La ficha del documento entero, del front matter (y, en `empresa/`, de su cabecera): la llevan todos sus
    fragmentos. Los documentos de fuera no tienen código, versión ni responsable: van vacíos."""
    card = {
        "source": metadata["source"],
        "folder": metadata["folder"],
        "title": metadata["title"],
        "url": metadata.get("url"),
        "license": metadata["license"],
        "official": metadata["official"],
        "reviewed": metadata["reviewed"],
        "trusted": not metadata["source"].startswith(UNTRUSTED_PREFIX),
    }
    if metadata["folder"] == COMPANY_FOLDER:
        return card | {"audience": company_audience(body)} | company_header(body)
    return card | {"audience": PUBLIC_AUDIENCE} | dict.fromkeys(COMPANY_FIELDS)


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


def read_pages(metadata: dict[str, Any], body: str) -> list[dict[str, Any]]:
    """Un PDF ya convertido, página a página (`leer_pdf()` de clase): la página es la unidad y se parte con
    `split_long`. La página sale de la marca `<!-- página N -->` de la conversión.

    Antes de unir las líneas (`join_lines`) se unen las palabras partidas con guion (desvío aprobado en la revisión
    de la muestra de TRAVEL-015): si no, quedaría «pasa- jeros»."""
    card = document_card(metadata, body)
    parts = PAGE_MARKER.split(body)
    # Todo el texto de un PDF convertido va en sus páginas: si falta la marca o hay texto antes, algo se perdería.
    if len(parts) == 1 or drop_invisible(parts[0]).strip():
        raise ValueError("su texto no empieza con la marca <!-- página 1 -->")
    frags = []
    for n, page in zip(parts[1::2], parts[2::2], strict=True):
        lines = [line for line in map(pdf_line, page.splitlines()) if line]
        lines = [line for line, reason in clean(lines) if not reason]
        lines = join_lines(HYPHEN_BREAK.sub(r"\1\2", "\n".join(lines)).splitlines())
        if not lines:  # una página sin texto, o solo con ruido, no da fragmento (desvío: clase no tenía ninguna)
            continue
        for j, piece in enumerate(split_long("\n".join(lines))):
            frags.append({**card, "section": f"({j + 1})" if j else "", "page": int(n), "text": piece})
    return frags


def read_sections(metadata: dict[str, Any], body: str) -> list[dict[str, Any]]:
    """Un Markdown (HTML convertido o `empresa/`) por secciones (`leer_md()` de clase).

    Desvío aprobado: clase corta solo en «## »; aquí en «# », «## » y «### », y la sección es la ruta de títulos
    desde el «##» («Francia › Seguridad»): el «#» es el título de la página. Un «####» no corta. Lo que va antes del
    primer «##» es la cabecera, como en clase.

    Se quitan los restos de página de cada sitio (`REMNANT_SECTIONS`, `REMNANT_TAIL`, `EXTERNAL_ICON`): clase no
    trocea HTML; la lista sale de la revisión de la muestra de TRAVEL-015.
    """
    card = document_card(metadata, body)
    source = metadata["source"]
    remnant_sections = next((v for prefix, v in REMNANT_SECTIONS.items() if source.startswith(prefix)), ())
    remnant_tail = next((v for prefix, v in REMNANT_TAIL.items() if source.startswith(prefix)), None)
    heading_suffix = next((v for prefix, v in HEADING_SUFFIX.items() if source.startswith(prefix)), None)
    frags = []
    path: list[tuple[int, str]] = []  # (nivel, título) de cada «##» y «###» abiertos
    skip_below: int | None = None  # el nivel de un título de resto: sus subtítulos también son resto
    for sec in HEADING_SPLIT.split(drop_invisible(EXTERNAL_ICON.sub("", body)).strip("\n")):
        lines = sec.splitlines()
        if not lines:  # un Markdown sin cuerpo
            continue
        heading = HEADING.match(lines[0])
        if heading:
            level, name = len(heading[1]), heading[2].strip()
            if heading_suffix:
                name = name.removesuffix(heading_suffix)
            if skip_below is not None and level > skip_below:
                continue
            skip_below = None
            # Un título cierra los de su nivel o más pequeños: un «###» sin «##» encima sale solo.
            path = [(lv, n) for lv, n in path if lv < level] + [(level, name)] if level > 1 else []
            if LINK.sub(r"\1", name) in remnant_sections:
                skip_below = level
                continue
            lines = lines[1:]
        if remnant_tail and remnant_tail in lines:
            lines = lines[: lines.index(remnant_tail)]
        text = "\n".join(lines).strip()
        section = " › ".join(n for _, n in path) or "Cabecera"
        # Como en clase: sin cuerpo, nada; la cabecera, solo si tiene 25 palabras o más.
        if not text or (section == "Cabecera" and word_count(text) < MIN_HEADER_WORDS):
            continue
        for j, piece in enumerate(split_long(text)):
            frags.append({**card, "section": section + (f" ({j + 1})" if j else ""), "page": None, "text": piece})
    return frags


def read_document(metadata: dict[str, Any], body: str) -> list[dict[str, Any]]:
    """Los fragmentos de un documento: por página si es un PDF convertido (lleva `pages`); si no, por secciones."""
    if "pages" in metadata:
        return read_pages(metadata, body)
    return read_sections(metadata, body)
