"""Lecturas guardadas de PaddleOCR-VL: del Markdown del modelo a texto, y su comprobación con la capa de texto.

Copia de `asistente/lectura.py` del tema 7, sesión 3 (`_celdas`, `tabla_a_texto`, `limpiar_markdown`, `cifras`,
`comprobar_con_capa`, `resumen_revision`), con los nombres en inglés. Sin `RUIDO` ni `sin_cabecera_ni_pie`: son las
reglas del logotipo y el pie de los PDF de DropLab. La lectura la genera TRAVEL-016 con el formato de
`08_leer_documentos.py --guardar`.
"""

import html
import json
import re
from pathlib import Path
from typing import Any

READER = "PaddleOCR-VL-1.6"


def load_reading(path: Path) -> dict[str, Any]:
    """La lectura guardada de un PDF (`{"pdf", "fecha", "equipo", "modelos", "carga", "paginas": [...]}`)."""
    return json.loads(path.read_text(encoding="utf-8"))


def _cells(row: str) -> list[str]:
    """Celdas de una fila HTML → columnas Markdown. Expande colspan con celdas vacías (regla de clase)."""
    cells = []
    for m in re.finditer(r"<(?:td|th)(?P<attrs>[^>]*)>(?P<texto>.*?)</(?:td|th)>", row, flags=re.S):
        cell = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", m["texto"]).replace("\\n", " "))).strip()
        span = re.search(r"\bcolspan\s*=\s*[\"']?(\d+)", m["attrs"], flags=re.I)
        count = int(span[1]) if span else 1
        cells.append(cell)
        cells.extend([""] * (count - 1))
    return cells


def table_to_text(table_html: str) -> str:
    """Una tabla HTML (como la devuelve PaddleOCR-VL) → filas «| a | b |». Menos tokens y se lee igual."""
    rows = [_cells(r) for r in re.findall(r"<tr[^>]*>(.*?)</tr>", table_html, flags=re.S)]
    return "\n".join("| " + " | ".join(r) + " |" for r in rows if any(r))


NOTE = re.compile(r"\$\s*([^$]*?)\s*\^\{+(\w+)\}+\s*\$")  # «$ Aceptados^{{1}} $» → «Aceptados (1)»


def clean_markdown(md: str) -> str:
    """Markdown de la lectura → texto: tablas en filas, notas al pie legibles, sin imágenes ni comentarios."""
    md = re.sub(r"<table.*?</table>", lambda m: "\n" + table_to_text(m.group()) + "\n", md, flags=re.S)
    md = re.sub(r"<div[^>]*>\s*<img[^>]*>\s*</div>|<img[^>]*>|<!--.*?-->", "", md, flags=re.S)
    md = NOTE.sub(lambda m: (m[1] + " " if m[1] else "") + f"({m[2]})", md)
    md = md.replace("\\n", " ")
    lines = [line.strip() for line in md.splitlines()]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


FIGURE = re.compile(r"\d+(?:[.,]\d+)*")


def figures(text: str) -> list[str]:
    """Los valores numéricos DISTINTOS de un texto (de dos o más dígitos: sin notas al pie ni números de lista)."""
    return list(dict.fromkeys(c for c in FIGURE.findall(text) if len(re.sub(r"\D", "", c)) >= 2))


def check_with_text_layer(reading: str, text_layer: str) -> dict[str, Any]:
    """¿Cada valor leído está en el texto que lleva dentro el PDF? Si no hay capa de texto, no se puede comprobar."""
    read = figures(reading)
    if len(text_layer.split()) < 20:
        return {"comprobable": False, "cifras": len(read), "en_capa": 0, "solo_en_lectura": read}
    in_layer = set(figures(text_layer))
    only = [c for c in read if c not in in_layer]
    return {"comprobable": True, "cifras": len(read), "en_capa": len(read) - len(only), "solo_en_lectura": only}


def review_summary(r: dict[str, Any]) -> str:
    """El resultado de la comprobación en una frase, como `resumen_revision` de clase."""
    if not r["comprobable"]:
        return f"escaneada, sin capa de texto: {r['cifras']} valores SIN COMPROBAR"
    if not r["solo_en_lectura"]:
        return f"{r['en_capa']}/{r['cifras']} valores coinciden con la capa de texto"
    return (
        f"{r['en_capa']}/{r['cifras']} valores en la capa de texto; {len(r['solo_en_lectura'])} solo en la imagen "
        f"(SIN COMPROBAR): {', '.join(r['solo_en_lectura'])}"
    )
