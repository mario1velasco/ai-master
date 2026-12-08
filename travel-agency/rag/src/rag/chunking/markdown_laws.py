"""El sitio de cada trozo en las leyes de `leyes/` (TRAVEL-022, propuesta de Mario): la ruta Libro · Título ·
Capítulo · Artículo con sus nombres, sacada de cómo escribe cada ley su estructura (el RDL 1/2007, la Directiva
2015/2302 y los Reglamentos 261/2004 y 2027/97).

Es lo único del troceo hecho a medida de unos documentos concretos: va aparte de `markdown.py` para poder quitarlo
si las medidas no lo justifican (entonces las leyes llevarían solo el título del documento).
"""

import re

from rag.chunking.common import Places, line_offsets

# La carpeta de las leyes: su sitio es la ruta Libro · Título · Capítulo · Artículo.
LAWS_FOLDER = "leyes"

# La estructura de las leyes: una línea con solo el nivel y su número. El índice del RDL («LIBRO PRIMERO.
# Disposiciones generales . . .») lleva más texto en la línea: no cuenta.
LAW_LEVEL = re.compile(r"(LIBRO|T[IÍ]TULO|CAP[IÍ]TULO) ([A-ZÁÉÍÓÚ]+)")
LEVEL_NAMES = {"LIBRO": "Libro", "TÍTULO": "Título", "TITULO": "Título", "CAPÍTULO": "Capítulo", "CAPITULO": "Capítulo"}
ROMAN = re.compile(r"[IVXLC]+")
# «Artículo 161.  Nombre.» (RDL), «Artículo 7» con el nombre debajo (Directiva, Reglamento 261/2004) o «Artículo 3 bis».
# «Artículo 2, apartado 1» (tabla del Anexo III de la Directiva) no es un artículo: lleva coma detrás del número.
ARTICLE = re.compile(r"Artículo (\d+(?: (?:bis|ter|quater))?|único)\.?(?:\s+(.+))?")
ANNEX = re.compile(r"ANEXO(?: ([IVX]+))?")
ANNEX_PART = re.compile(r"Parte [A-Z]")
PROVISION = re.compile(r"Disposición (?:adicional|transitoria|derogatoria|final)\b.*")
# Un nombre en la línea de abajo es corto y no acaba en punto (el texto del artículo, sí).
MAX_NAME_CHARS = 150
# Textos consolidados cuyos artículos no tienen nombre: la línea de abajo ya es el texto (Reglamento 2027/97).
UNNAMED_ARTICLES = {"reglamento_ce_2027_97_consolidado.pdf"}
# Los niveles de la ruta, de fuera adentro: uno nuevo cierra los de su altura y los de dentro.
LEVEL_ORDER = ("Libro", "Título", "Capítulo", "Artículo")


def level_label(kind: str, number: str, name: str) -> str:
    """«LIBRO CUARTO» + nombre → «Libro cuarto. Viajes combinados…»; «CAPITULO I» (sin tilde) → «Capítulo I». Un
    nombre en mayúsculas (los capítulos de la Directiva) pasa a minúsculas con la inicial en mayúscula."""
    number = number if ROMAN.fullmatch(number) else number.lower()
    if name.isupper():
        name = name[0] + name[1:].lower()
    return f"{LEVEL_NAMES[kind]} {number}" + (f". {name}" if name else "")


def next_line_name(lines: list[tuple[int, str]], i: int) -> str:
    """El nombre que va en la línea de abajo de un nivel o un artículo, si lo es: corta y sin punto final."""
    if i + 1 >= len(lines):
        return ""
    candidate = lines[i + 1][1].strip()
    is_structure = LAW_LEVEL.fullmatch(candidate) or ARTICLE.fullmatch(candidate) or ANNEX.fullmatch(candidate)
    if not candidate or is_structure or len(candidate) > MAX_NAME_CHARS or candidate.endswith((".", ":", ";")):
        return ""
    return candidate


def law_citation(path: list[str]) -> str:
    """El sitio de la cita, corto: «Artículo 161. Responsabilidad…» → «art. 161»; en un anexo, «Anexo I · Parte A»;
    cualquier otro nivel, el último tal cual."""
    last = path[-1]
    article = ARTICLE.fullmatch(last.split(". ", 1)[0]) if last.startswith("Artículo ") else None
    if article:
        return f"art. {article[1]}"
    return " · ".join(path) if path[0].startswith("Anexo") else last


def outer_levels(levels: dict[str, str], kind: str) -> dict[str, str]:
    """Los niveles abiertos que quedan por fuera de uno nuevo de tipo `kind` (un «Título» deja el «Libro»)."""
    return {name: label for name, label in levels.items() if name in LEVEL_ORDER[: LEVEL_ORDER.index(kind)]}


def law_places(text: str, file_name: str) -> Places:
    """En una ley: la ruta Libro · Título · Capítulo · Artículo con sus nombres (los niveles que tenga cada ley). Los
    considerandos llevan «Considerandos»; un anexo cierra la ruta («Anexo I · Parte A») y dentro de él no hay
    artículos; una disposición («Disposición transitoria primera…») también la cierra."""
    lines = line_offsets(text)
    places: Places = []
    levels: dict[str, str] = {}  # «Libro», «Título», «Capítulo», «Artículo» abiertos
    in_annex = False
    for i, (position, raw) in enumerate(lines):
        line = raw.strip()
        if level := LAW_LEVEL.fullmatch(line):
            if in_annex:
                continue
            kind = LEVEL_NAMES[level[1]]
            levels = outer_levels(levels, kind)
            levels[kind] = level_label(level[1], level[2], next_line_name(lines, i))
        elif (article := ARTICLE.fullmatch(line)) and not in_annex:
            name = (article[2] or "").strip().rstrip(".")
            if not name and file_name not in UNNAMED_ARTICLES:
                name = next_line_name(lines, i)
            levels = outer_levels(levels, "Artículo")
            levels["Artículo"] = f"Artículo {article[1]}" + (f". {name}" if name else "")
        elif annex := ANNEX.fullmatch(line):
            in_annex = True
            levels = {"Anexo": "Anexo" + (f" {annex[1]}" if annex[1] else "")}
        elif in_annex and ANNEX_PART.fullmatch(line):
            levels = {"Anexo": levels["Anexo"], "Parte": line}
        elif PROVISION.fullmatch(line):
            in_annex = False
            levels = {"Disposición": " ".join(line.split()).rstrip(".")}
        elif line.startswith("Considerando") and not levels:
            levels = {"Considerandos": "Considerandos"}
        else:
            continue
        path = list(levels.values())
        places.append((position, " · ".join(path), law_citation(path)))
    return places
