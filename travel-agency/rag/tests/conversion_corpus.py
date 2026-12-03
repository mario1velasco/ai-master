"""Corpus pequeño para los tests de la conversión (TRAVEL-015), con la forma de `rag/corpus/`."""

from pathlib import Path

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

SOURCES_HEADER = (
    "# Fuentes del corpus\n"
    "\n"
    "| Archivo | Título | URL | Descarga | Licencia | Carpeta | En git | SHA-256 |\n"
    "|---|---|---|---|---|---|---|---|\n"
)


def build_corpus(root: Path) -> Path:
    """Escribe los originales y su `SOURCES.md` en `root` y lo devuelve."""
    company = root / COMPANY_DOC
    company.parent.mkdir(parents=True)
    company.write_text(COMPANY_TEXT, encoding="utf-8")
    rows = [
        f"| {COMPANY_DOC} | Viajes Nimbo · Política de cancelación y reembolsos | — | 2026-11-07 | "
        "Apache 2.0 (nuestros) | empresa | sí | — |",
    ]
    (root / "SOURCES.md").write_text(SOURCES_HEADER + "\n".join(rows) + "\n", encoding="utf-8")
    return root
