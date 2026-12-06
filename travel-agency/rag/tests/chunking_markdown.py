"""Un `markdown/` pequeño con la forma del de la fase 4, para los tests del troceo (TRAVEL-017).

Cada documento es su front matter (como lo escribe `rag.conversion`) y su cuerpo. Los textos imitan los del corpus
real (una ley por páginas, una página de Exteriores con varios niveles de título, una política de `empresa/`), pero
son cortos e inventados: AESA y Exteriores no están en git y los tests no pueden leer el `markdown/` real.
"""

import json
from pathlib import Path
from typing import Any

from rag.conversion.convert import front_matter
from rag.utils import write_via_temp_file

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
        write_document(markdown_dir, relative, metadata, body)
    return markdown_dir


def read_chunks(path: Path) -> list[dict[str, Any]]:
    """Los fragmentos de un `chunks.jsonl`, uno por línea."""
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def write_document(markdown_dir: Path, relative: str, metadata: dict[str, Any], body: str) -> None:
    write_via_temp_file(markdown_dir / relative, front_matter(metadata) + body.encode("utf-8"))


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


# Una página de cada sitio web con los restos que la revisión de la muestra de TRAVEL-015 dejó para el troceo.
TU_EUROPA = "salud/tueuropa_prueba.md"
EXTERIORES_NEWS = "seguridad/exteriores/exteriores_prueba_italia.md"
AESA = "seguridad/aesa/aesa_prueba.md"
EASA = "seguridad/easa/easa_prueba.md"


def html_metadata(source: str, folder: str) -> dict[str, Any]:
    return {
        "source": source,
        "title": f"Página de prueba {source}",
        "url": "https://example.org/prueba",
        "license": "Reutilización libre",
        "folder": folder,
        "official": True,
        "sha256": "3" * 64,
        "method": "html",
        "reviewed": True,
    }


# Partes sin texto: una ley con una página que solo es ruido y otra vacía, y una política con la cabecera corta y
# una sección que solo tiene su título.
EMPTY_PAGES_LAW = "leyes/rdl_paginas_vacias_prueba.md"
SHORT_POLICY = "empresa/politicas/equipaje_prueba.md"
# Una página que salta del «#» al «###» sin «##», como la FAQ de Tu Europa y Dangerous Goods de EASA.
SKIPPED_LEVELS = "seguridad/easa/easa_niveles_prueba.md"

# Una página de Exteriores cuya cabecera es solo la imagen del banner (4 palabras: menos de 25).
BANNER_PAGE = "seguridad/exteriores/exteriores_prueba_grecia.md"

# Caracteres invisibles de formato: los U+200B de Exteriores dentro de palabras, y en una ley el guion blando
# (U+00AD, también invisible) al final de línea, que se sigue uniendo.
INVISIBLE_PAGE = "seguridad/exteriores/exteriores_prueba_alemania.md"
INVISIBLE_LAW = "leyes/ley_invisibles_prueba.md"


EXTRA_DOCUMENTS: dict[str, tuple[dict[str, Any], str]] = {
    EMPTY_PAGES_LAW: (
        pdf_metadata("leyes/rdl_paginas_vacias_prueba.pdf", "leyes"),
        "<!-- página 1 -->\n"
        "Artículo 1. Objeto.\n"
        "Esta ley regula los derechos de los consumidores.\n"
        "<!-- página 2 -->\n"
        "BOLETÍN OFICIAL DEL ESTADO\n"
        "LEGISLACIÓN CONSOLIDADA\n"
        "Página 2\n"
        "<!-- página 3 -->\n",
    ),
    SHORT_POLICY: (
        {
            "source": SHORT_POLICY,
            "title": "Viajes Nimbo · Política de equipaje",
            "license": "Apache 2.0 (nuestros)",
            "folder": "empresa",
            "official": False,
            "method": "copy",
            "reviewed": True,
        },
        "# Viajes Nimbo · Política de equipaje\n"
        "Documento POL-EQU-01 · Versión 1 · Vigente desde 01/03/2025\n"
        "Responsable: Operaciones\n"
        "Ámbito: politicas · Público: cliente\n\n"
        "## Equipaje especial\n\n"
        "## Equipaje de mano\n"
        "Una pieza de hasta 8 kg por pasajero.\n",
    ),
    TU_EUROPA: (
        html_metadata("salud/tueuropa_prueba.html", "salud"),
        "# Cobertura médica para estancias temporales\n\n"
        "Aunque no lleves la tarjeta sanitaria europea, no pueden negarte la asistencia médica. Como ciudadano "
        "de la UE, si enfermas durante una estancia temporal en otro país, tienes derecho a la asistencia que no "
        "pueda esperar.\n\n"
        "## Solicitar la tarjeta sanitaria europea (TSE)\n\n"
        "Es siempre gratuita.\n\n"
        "### Elegir país Abrir Cerrar\n\n"
        "* [Alemania](https://europa.eu/youreurope/search-results/index_es.htm?countryCode=DE)\n"
        "* [Austria](https://europa.eu/youreurope/search-results/index_es.htm?countryCode=AT)\n\n"
        "## ¿Necesitas recurrir a los servicios de asistencia?\n\n"
        "Última comprobación: 16/09/2026\n\n"
        "Compartir esta página\n\n"
        '* [Facebook](https://www.facebook.com/share.php?u=https://europa.eu "Compartir en Facebook")\n'
        "* e-mail\n",
    ),
    EXTERIORES_NEWS: (
        html_metadata("seguridad/exteriores/exteriores_prueba_italia.html", "seguridad"),
        "# Detalle recomendaciones de viaje\n\n"
        "## Italia\n\n"
        "Se recomienda registrar sus datos en el [Registro de viajeros​"
        "<!-- imagen: Se abre en ventana nueva (/Style%20Library/PC/Img/icons/icon-external-link.svg) -->]"
        '(https://registroviajeros.exteriores.gob.es/ "Se abre en ventana nueva").\n\n'
        "## Más información\n\n"
        "* [Albares recibe a los cancilleres de la Cumbre Iberoamericana](/es/Comunicacion/NotasPrensa/prueba)\n",
    ),
    AESA: (
        html_metadata("seguridad/aesa/aesa_prueba.html", "seguridad"),
        "# Pasajeros\n\n"
        "## ¿Qué no puedo transportar como equipaje de mano?\n\n"
        "Los líquidos, en envases de 100 ml o menos.\n\n"
        "### ¿No encuentras lo que buscas?\n\n"
        '[<!-- imagen: Preguntas frecuentes (/sites/default/files/preguntasFre.PNG) -->](/es/preguntas-frecuentes "Preguntas frecuentes")\n\n'  # noqa: E501
        '## [Preguntas frecuentes](/es/preguntas-frecuentes "Preguntas frecuentes")\n\n'
        '[<!-- imagen: Contact us (/sites/default/files/contacta_0.PNG) -->](/es/consultas "Contact us")\n\n'
        '## [Contacta](/es/consultas "Contacta")\n\n'
        '#### [¿Qué no puedo transportar como equipaje de mano?](#parrafo-mano "¿Qué no puedo transportar?")\n',
    ),
    EASA: (
        html_metadata("seguridad/easa/easa_prueba.html", "seguridad"),
        "## You are here\n\n"
        "* [Home](/en)\n"
        "* [Domains](/en/domains)\n"
        "* Dangerous Goods\n\n"
        "# Dangerous Goods\n\n"
        "Some items are forbidden on board. Others are only allowed in cabin baggage or in checked baggage, and some "
        "need the approval of the airline before you fly with them.\n",
    ),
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
    SKIPPED_LEVELS: (
        html_metadata("seguridad/easa/easa_niveles_prueba.html", "seguridad"),
        "# Dangerous Goods\n\n"
        "### Lithium batteries\n\n"
        "Spare batteries go in cabin baggage.\n\n"
        "### E-cigarettes\n\n"
        "E-cigarettes are not allowed in checked baggage.\n\n"
        "## Liquids\n\n"
        "### Medicines\n\n"
        "Medicines are allowed in cabin baggage.\n",
    ),
    BANNER_PAGE: (
        html_metadata("seguridad/exteriores/exteriores_prueba_grecia.html", "seguridad"),
        "# Detalle recomendaciones de viaje\n\n"
        "<!-- imagen (/es/PublishingImages/Representaciones/RecomendacionesViaje.jpg?width=1440) -->\n\n"
        "## Grecia\n\n"
        "Se recomienda viajar con el DNI o el pasaporte en vigor.\n",
    ),
    INVISIBLE_PAGE: (
        html_metadata("seguridad/exteriores/exteriores_prueba_alemania.html", "seguridad"),
        "# Detalle recomendaciones de viaje\n\n"
        "## Alemania\n\n"
        "Para entrar en Alemani\u200ba basta el DNI, pero por d\u200besconocimiento\u200b se viaja con pasaporte.\n",
    ),
    INVISIBLE_LAW: (
        pdf_metadata("leyes/ley_invisibles_prueba.pdf", "leyes"),
        "<!-- página 1 -->\nArtículo 1\nLos pasa\u00ad\njeros reci\u200bbirán la compensación.\n",
    ),
}


def add_document(markdown_dir: Path, relative: str) -> None:
    """Añade al `markdown/` uno de los documentos de `EXTRA_DOCUMENTS`."""
    write_document(markdown_dir, relative, *EXTRA_DOCUMENTS[relative])
