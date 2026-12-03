"""Corpus pequeño para los tests de la conversión (TRAVEL-015), con la forma de `rag/corpus/`."""

import hashlib
from pathlib import Path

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

SOURCES_HEADER = (
    "# Fuentes del corpus\n"
    "\n"
    "| Archivo | Título | URL | Descarga | Licencia | Carpeta | En git | SHA-256 |\n"
    "|---|---|---|---|---|---|---|---|\n"
)


def write_pdf(path: Path, pages: tuple[str, ...]) -> None:
    """Un PDF con capa de texto: una página por texto (las líneas, con «\\n»)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with pymupdf.open() as doc:
        for text in pages:
            doc.new_page().insert_text((72, 72), text)
        doc.save(path)


def sha256(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def build_corpus(root: Path) -> Path:
    """Escribe los originales y su `SOURCES.md` en `root` y lo devuelve."""
    company = root / COMPANY_DOC
    company.parent.mkdir(parents=True)
    company.write_text(COMPANY_TEXT, encoding="utf-8")
    write_pdf(root / LAW_DOC, LAW_PAGES)
    rows = [
        f"| {COMPANY_DOC} | Viajes Nimbo · Política de cancelación y reembolsos | — | 2026-11-07 | "
        "Apache 2.0 (nuestros) | empresa | sí | — |",
        f"| {LAW_DOC} | Reglamento (CE) n.º 261/2004 | {LAW_URL} | 2026-11-07 | "
        f"Reutilización libre UE (Decisión 2011/833/UE) | leyes | sí | {sha256(root / LAW_DOC)} |",
    ]
    (root / "SOURCES.md").write_text(SOURCES_HEADER + "\n".join(rows) + "\n", encoding="utf-8")
    return root
