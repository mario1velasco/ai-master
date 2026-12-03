"""Corpus pequeño para los tests de la conversión (TRAVEL-015), con la forma de `rag/corpus/`."""

import hashlib
import json
from pathlib import Path
from typing import Any

import pymupdf

# Documento de empresa/ con la cabecera de TRAVEL-004 (la que lee leer_md de S2/10_corpus.py).
COMPANY_DOC = "empresa/politicas/cancelacion_reembolsos.md"
COMPANY_TEXT = (
    "# Viajes Nimbo · Política de cancelación y reembolsos\n"
    "Documento POL-CAN-2025-02 · Versión 2 · Vigente desde 01/03/2025\n"
    "Responsable: Atención al cliente\n"
    "Ámbito: politicas · Público: cliente\n"
    "\n"
    "Cancelar con más de 30 días de antelación no tiene gastos.\n"
)

# Ley en PDF con capa de texto: el texto de cada página, tal como se escribe en el PDF.
LAW_DOC = "leyes/reglamento_ce_261_2004.pdf"
LAW_URL = "https://eur-lex.europa.eu/legal-content/ES/TXT/PDF/?uri=CELEX:32004R0261"
LAW_PAGES = (
    "REGLAMENTO (CE) No 261/2004\nArtículo 7\nDerecho a compensación: 250 euros.",
    "Artículo 8\nDerecho a reembolso o a transporte alternativo.",
)

# Página web: el documento está en <main>; menú, cabecera y pie del sitio, fuera.
HTML_DOC = "seguridad/easa/easa_travelling_with_children.html"
HTML_MAIN_TEXT = ("Travelling with children", "EASA strongly recommends the use of approved child seats on board.")
HTML_MENU_TEXT = ("Skip to main content", "The Agency", "Annual Programmes", "Cookie policy")
HTML_TEXT = f"""<!DOCTYPE html>
<html><head><title>EASA</title><style>body {{ color: black; }}</style></head>
<body>
<a href="#main">{HTML_MENU_TEXT[0]}</a>
<header><nav><ul><li><a href="/agency">{HTML_MENU_TEXT[1]}</a></li>
<li><a href="/reports">{HTML_MENU_TEXT[2]}</a></li></ul></nav></header>
<main id="main"><h1>{HTML_MAIN_TEXT[0]}</h1><p>{HTML_MAIN_TEXT[1]}</p></main>
<footer><a href="/cookies">{HTML_MENU_TEXT[3]}</a></footer>
</body></html>
"""

# PDF que se lee con PaddleOCR-VL (capa de texto rota) y su lectura guardada, con el formato de `08 --guardar`.
OCR_DOC = "salud/sanidad_la_salud_tambien_viaja_2025.pdf"
READINGS_DIR = "readings"  # junto a la carpeta del corpus
OCR_TEXT_LAYER = (
    "Antes del viaje\nNo dejes para el f\n dejes para el final los aspectos sanitarios.\n"
    "Consulta un Centro de Vacunación Internacional 45 días antes del viaje.\nFiebre amarilla\n"
    "Vacuna recomendada en zonas de riesgo\n"
)
OCR_MARKDOWN = (
    "## Antes del viaje\n\nNo dejes para el final los aspectos sanitarios. Consulta un Centro de Vacunación "
    "Internacional 45 días antes del viaje.\n\n<table><tr><th>Vacuna</th><th>Validez</th></tr>"
    "<tr><td>Fiebre amarilla</td><td>10 años</td></tr></table>\n"
)
OCR_READING: dict[str, Any] = {
    "pdf": "sanidad_la_salud_tambien_viaja_2025.pdf",
    "fecha": "03/12/2026 10:00",
    "equipo": "x86_64",
    "modelos": {"vl": "PaddleOCR-VL-1.6 0.9B (motor transformers, GPU)"},
    "carga": {"PaddleOCR-VL": 9.5},
    "paginas": [
        {
            "n": 1,
            "clase": "digital",
            "capa_texto": OCR_TEXT_LAYER,
            "texto_segundos": 0.01,
            "vl": {"markdown": OCR_MARKDOWN, "segundos": 24.6},
        }
    ],
}

SOURCES_HEADER = (
    "# Fuentes del corpus\n"
    "\n"
    "| Archivo | Título | URL | Descarga | Licencia | Carpeta | En git | SHA-256 |\n"
    "|---|---|---|---|---|---|---|---|\n"
)


def write_pdf(path: Path, pages: tuple[str, ...]) -> None:
    """Un PDF con capa de texto: una página por texto (las líneas, con «\\n»)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(pdf_bytes(pages))


def sha256(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def add_source(root: Path, relative: str, content: bytes, *, folder: str, row_sha256: str | None = None) -> Path:
    """Añade al corpus un original y su fila en `SOURCES.md` (con su huella, o con `row_sha256` si se pasa)."""
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    digest = row_sha256 or sha256(path)
    url = f"https://example.org/{relative}"
    row = f"| {relative} | Documento de prueba | {url} | 2026-11-07 | Libre | {folder} | sí | {digest} |"
    with (root / "SOURCES.md").open("a", encoding="utf-8") as f:
        f.write(row + "\n")
    return path


def pdf_bytes(pages: tuple[str, ...]) -> bytes:
    """Un PDF con capa de texto en memoria; una página vacía si su texto es «»."""
    with pymupdf.open() as doc:
        for text in pages:
            page = doc.new_page()
            if text:
                page.insert_text((72, 72), text)
        return doc.tobytes()


def write_reading(readings_dir: Path, relative: str, reading: dict[str, Any]) -> None:
    """Guarda la lectura de PaddleOCR-VL del PDF `relative`: en su misma ruta dentro de las lecturas, con `.json`."""
    path = (readings_dir / relative).with_suffix(".json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(reading), encoding="utf-8")


def build_corpus(root: Path) -> Path:
    """Escribe los originales y su `SOURCES.md` en `root` y lo devuelve."""
    company = root / COMPANY_DOC
    company.parent.mkdir(parents=True)
    company.write_text(COMPANY_TEXT, encoding="utf-8")
    write_pdf(root / LAW_DOC, LAW_PAGES)
    write_pdf(root / OCR_DOC, (OCR_TEXT_LAYER,))
    write_reading(root.parent / READINGS_DIR, OCR_DOC, OCR_READING)
    (root / HTML_DOC).parent.mkdir(parents=True)
    (root / HTML_DOC).write_text(HTML_TEXT, encoding="utf-8")
    rows = [
        f"| {COMPANY_DOC} | Viajes Nimbo · Política de cancelación y reembolsos | — | 2026-11-07 | "
        "Apache 2.0 (nuestros) | empresa | sí | — |",
        f"| {LAW_DOC} | Reglamento (CE) n.º 261/2004 | {LAW_URL} | 2026-11-07 | "
        f"Reutilización libre UE (Decisión 2011/833/UE) | leyes | sí | {sha256(root / LAW_DOC)} |",
        f"| {HTML_DOC} | EASA · Travelling with children | https://www.easa.europa.eu/en/travelling-with-children | "
        f"2026-11-07 | Reutilización con cita (aviso legal de EASA) | seguridad | sí | {sha256(root / HTML_DOC)} |",
        f"| {OCR_DOC} | Ministerio de Sanidad · Nuestra salud también viaja | https://www.sanidad.gob.es/guia.pdf | "
        "2026-11-07 | Reutilización libre (aviso legal del Ministerio de Sanidad) | salud | no | "
        f"{sha256(root / OCR_DOC)} |",
    ]
    (root / "SOURCES.md").write_text(SOURCES_HEADER + "\n".join(rows) + "\n", encoding="utf-8")
    return root
