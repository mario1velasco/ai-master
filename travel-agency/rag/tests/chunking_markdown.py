"""Un `markdown/` pequeño con la forma del de la fase 4, para los tests del troceo (TRAVEL-017).

Cada documento es su front matter (como lo escribe `rag.conversion`) y su cuerpo. Los textos imitan los del corpus
real (una ley por páginas, una página de Exteriores con varios niveles de título, una política de `empresa/`), pero
son cortos e inventados: AESA y Exteriores no están en git y los tests no pueden leer el `markdown/` real.
"""

from pathlib import Path
from typing import Any

from rag.conversion.convert import front_matter

LAW = "leyes/reglamento_prueba.md"
# Una página de 400 palabras (40 líneas de 10): pasa de las 320 de clase y se parte por líneas en 32 + 8.
LONG_PAGE = "".join(f"Línea {n} del artículo 3 con diez palabras de relleno.\n" for n in range(1, 41))
# Lo mismo en una sección de Markdown: 40 líneas de 10 palabras.
LONG_SECTION = "".join(f"Teléfono {n} del consulado con diez palabras de relleno.\n" for n in range(1, 41))
EXTERIORES = "seguridad/exteriores/exteriores_prueba.md"
POLICY = "empresa/politicas/cancelacion_prueba.md"

DOCUMENTS: dict[str, tuple[dict[str, Any], str]] = {
    LAW: (
        {
            "source": "leyes/reglamento_prueba.pdf",
            "title": "Reglamento de prueba, derechos de los pasajeros",
            "url": "https://eur-lex.europa.eu/prueba",
            "license": "Reutilización libre UE (Decisión 2011/833/UE)",
            "folder": "leyes",
            "official": True,
            "sha256": "0" * 64,
            "method": "text",
            "pages": 3,
            "reviewed": True,
        },
        "<!-- página 1 -->\n"
        # La cabecera del DOUE, como al principio de las páginas pares del 261/2004.
        "L 46/1\n"
        "ES\n"
        "Diario Oficial de la Unión Europea\n"
        "17.2.2004\n"
        "REGLAMENTO DE PRUEBA\n"
        "Artículo 1\n"
        "Los pasajeros recibirán una compensación por valor de 250 euros.\n"
        # Un «ES» que es un dato del texto, lejos de la cabecera: se queda.
        "Estados miembros citados:\n"
        "ES\n"
        "FR\n"
        "<!-- página 2 -->\n"
        "Artículo 2\n"
        "Cuando se haga referencia al presente artículo, los pasa-\n"
        "jeros recibirán una compensación\n"
        "por valor de 400 euros.\n"
        "La compañía aérea ofrecerá asistencia gratuita.\n"
        "<!-- página 3 -->\n" + LONG_PAGE,
    ),
    EXTERIORES: (
        {
            "source": "seguridad/exteriores/exteriores_prueba.html",
            "title": "Exteriores · Recomendaciones de viaje: Prueba",
            "url": "https://www.exteriores.gob.es/prueba",
            "license": "Solo uso privado",
            "folder": "seguridad",
            "official": True,
            "sha256": "1" * 64,
            "method": "html",
            "reviewed": True,
        },
        "# Detalle recomendaciones de viaje\n\n"
        "## Francia\n\n"
        "Recomendaciones vigentes a 7 de noviembre de 2026.\n\n"
        "### Seguridad\n\n"
        "Es aconsejable adoptar un mínimo de precauciones en los transportes públicos.\n\n"
        "#### En París\n\n"
        "Cuidado con los carteristas en el metro.\n\n"
        "### Direcciones y teléfonos\n\n" + LONG_SECTION,
    ),
    POLICY: (
        {
            "source": "empresa/politicas/cancelacion_prueba.md",
            "title": "Viajes Nimbo · Política de cancelación y reembolsos",
            "license": "Apache 2.0 (nuestros)",
            "folder": "empresa",
            "official": False,
            "method": "copy",
            "reviewed": True,
        },
        "# Viajes Nimbo · Política de cancelación y reembolsos\n"
        "Documento POL-CAN-2025-02 · Versión 2 · Vigente desde 01/03/2025\n"
        "Responsable: Atención al cliente\n"
        "Ámbito: politicas · Público: cliente\n"
        "Este documento sustituye a POL-CAN-2023-01 para todas las cancelaciones solicitadas desde el 01/03/2025.\n\n"
        "## Cancelación de un paquete\n"
        "La penalización depende de los días que faltan para la salida.\n",
    ),
}


def build_markdown(markdown_dir: Path) -> Path:
    """Escribe los documentos en `markdown_dir`, en su carpeta, como los deja `python -m rag.conversion`."""
    for relative, (metadata, body) in DOCUMENTS.items():
        path = markdown_dir / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(front_matter(metadata) + body.encode("utf-8"))
    return markdown_dir


# La versión anterior de la política, en `historico/` (el caso «versión derogada»). Solo la añaden los tests que la
# necesitan: el corpus base son los 3 documentos de arriba.
POLICY_V1 = "empresa/politicas/historico/cancelacion_prueba_v1.md"
# Una ley del BOE, un texto consolidado de EUR-Lex y una guía leída con PaddleOCR-VL, con su ruido de página.
BOE_LAW = "leyes/rdl_prueba.md"
CONSOLIDATED_LAW = "leyes/consolidado_prueba.md"
HEALTH_GUIDE = "salud/sanidad_prueba.md"


def pdf_metadata(source: str, folder: str, method: str = "text", reviewed: bool = True) -> dict[str, Any]:
    return {
        "source": source,
        "title": f"Documento de prueba {source}",
        "url": "https://example.org/prueba",
        "license": "Reutilización libre",
        "folder": folder,
        "official": True,
        "sha256": "2" * 64,
        "method": method,
        "pages": 1,
        "reviewed": reviewed,
    }


EXTRA_DOCUMENTS: dict[str, tuple[dict[str, Any], str]] = {
    BOE_LAW: (
        pdf_metadata("leyes/rdl_prueba.pdf", "leyes"),
        "<!-- página 1 -->\n"
        "Artículo 1. Ámbito de aplicación.\n"
        "Esta ley se aplica a las relaciones entre consumidores y empresarios.\n"
        "BOLETÍN OFICIAL DEL ESTADO\n"
        "LEGISLACIÓN CONSOLIDADA\n"
        "Página 1\n",
    ),
    CONSOLIDATED_LAW: (
        pdf_metadata("leyes/consolidado_prueba.pdf", "leyes"),
        "<!-- página 1 -->\n"
        "1997R2027 — ES — 30.05.2002 — 001.001 — 1\n"
        "▼B\n"
        "Artículo 1\n"
        "El presente Reglamento desarrolla la responsabilidad de las compañías aéreas.\n",
    ),
    HEALTH_GUIDE: (
        pdf_metadata("salud/sanidad_prueba.pdf", "salud", method="paddleocr-vl", reviewed=False),
        "<!-- página 1 · PaddleOCR-VL-1.6 · sin revisar · 1/1 cifras en la capa de texto -->\n"
        "LA SALUD TAMBIÉN VIAJA\n"
        "## Antes del viaje\n"
        "Vacúnese al menos 4 semanas antes del viaje.\n",
    ),
    POLICY_V1: (
        {
            "source": POLICY_V1,
            "title": "Viajes Nimbo · Política de cancelación y reembolsos (versión anterior)",
            "license": "Apache 2.0 (nuestros)",
            "folder": "empresa",
            "official": False,
            "method": "copy",
            "reviewed": True,
        },
        "# Viajes Nimbo · Política de cancelación y reembolsos (versión anterior)\n"
        "Documento POL-CAN-2023-01 · Versión 1 · Vigente desde 01/09/2023\n"
        "Responsable: Atención al cliente\n"
        "Ámbito: politicas · Público: cliente\n\n"
        "## Cancelación de un paquete\n"
        "Con más de 15 días de antelación, la cancelación no tiene coste.\n",
    ),
}


def add_document(markdown_dir: Path, relative: str) -> None:
    """Añade al `markdown/` uno de los documentos de `EXTRA_DOCUMENTS`."""
    metadata, body = EXTRA_DOCUMENTS[relative]
    path = markdown_dir / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(front_matter(metadata) + body.encode("utf-8"))
