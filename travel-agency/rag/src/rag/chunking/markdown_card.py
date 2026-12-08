"""La ficha de cada documento de la fase 4 (`rag/markdown/`): el front matter y, en `empresa/`, su cabecera
(TRAVEL-017). La llevan todos los trozos del documento.

Copia de `leer_md` y `estado_normalizado` de `10_corpus.py` del tema 7 S2.
"""

import re
from pathlib import Path
from typing import Any

import yaml

from rag.chunking.common import COMPANY_FIELDS, PUBLIC_AUDIENCE
from rag.constants import COMPANY_FOLDER

# Lo que no es fiable (`PROYECTO.md` §9): el documento trampa de `empresa/pruebas/`, con una instrucción inyectada.
UNTRUSTED_PREFIX = f"{COMPANY_FOLDER}/pruebas/"
# Lo que `document_card` lee del front matter: sin una de estas claves, el Markdown no vale.
REQUIRED_KEYS = ("source", "folder", "title", "license", "official", "reviewed")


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
    """Público, código, versión, vigencia y responsable de la cabecera de un documento de `empresa/` (`leer_md()` de
    clase): las líneas 2 a 4, unidas con « · ». La versión entra en la clave, como «LOG-2026-06 v1.1» de `lectura.py`.
    El público («Ámbito: interno · Público: interno», TRAVEL-019) con una regex como la de «Responsable»; sin
    «Público:», null: no es de cliente, así que el filtro de la búsqueda no lo deja pasar."""
    header = " · ".join(line for line in body.splitlines()[1:4] if line and not line.startswith("#"))
    code = (re.search(r"Documento ([A-Z0-9-]+)", header) or [None, ""])[1]
    version = (re.search(r"Versión (\d+)", header) or [None, ""])[1]
    valid_from = (re.findall(r"\d{2}/\d{2}/\d{4}", header) or [""])[0]
    owner_match = re.search(r"Responsable: ([^·.]+)", header)  # `(… or [None, ""])[1].strip()` en clase (ty)
    owner = owner_match[1].strip() if owner_match else ""
    audience_match = re.search(r"Público: (\w+)", header)
    return {
        "audience": audience_match[1] if audience_match else None,
        "code": code,
        "version": version,
        "valid_from": valid_from,
        "owner": owner,
        "key": (f"{code} v{version}" if version else code) or None,  # sin «Documento …», sin clave
        "status": normalized_status(header),
    }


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
        return card | company_header(body)
    return card | {"audience": PUBLIC_AUDIENCE} | dict.fromkeys(COMPANY_FIELDS)
