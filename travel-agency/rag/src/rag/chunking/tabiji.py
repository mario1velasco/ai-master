"""El lector de tabiji (`rag/corpus/general/tabiji/`, Parquet), TRAVEL-018: un fragmento por idea, con su ficha.

Como `leer_llamada()` de `10_corpus.py` del tema 7 S2: un lector propio de datos que no son documentos; `build` pone
sus fragmentos detrás del Markdown.
"""

import json
from pathlib import Path
from typing import Any

import duckdb

from rag.chunking.common import COMPANY_FIELDS, PUBLIC_AUDIENCE, split_long

# tabiji (TRAVEL-018): las ciudades de nuestros aeropuertos (`database/data/aeropuertos.csv`), con su nombre en
# tabiji, en español y su país. Si cambian los aeropuertos, se actualiza a mano: `rag` no lee `database/`.
OUR_CITIES = {
    "Paris": ("París", "Francia"),
    "Nice": ("Niza", "Francia"),
    "Rome": ("Roma", "Italia"),
    "Milan": ("Milán", "Italia"),
    "Lisbon": ("Lisboa", "Portugal"),
    "Porto": ("Oporto", "Portugal"),
    "Frankfurt": ("Fráncfort", "Alemania"),
    "Munich": ("Múnich", "Alemania"),
    "London": ("Londres", "Reino Unido"),
    "Amsterdam": ("Ámsterdam", "Países Bajos"),
    "New York City": ("Nueva York", "Estados Unidos"),
    "Madrid": ("Madrid", "España"),
    "Barcelona": ("Barcelona", "España"),
    "Málaga": ("Málaga", "España"),
    "Valencia": ("Valencia", "España"),
    "Seville": ("Sevilla", "España"),
    "Palma de Mallorca": ("Palma", "España"),
    "Bilbao": ("Bilbao", "España"),
    "Tenerife": ("Tenerife", "España"),
}
# Nuestros 8 países por su código ISO (las filas de `safety`), con su nombre en español.
OUR_COUNTRIES = {
    "ES": "España",
    "FR": "Francia",
    "IT": "Italia",
    "PT": "Portugal",
    "DE": "Alemania",
    "NL": "Países Bajos",
    "GB": "Reino Unido",
    "US": "Estados Unidos",
}
TABIJI_SCAMS = "tabiji_scams.parquet"
TABIJI_SAFETY = "tabiji_safety.parquet"
# Las secciones de `safety` que sirven a un viajero español, con su nombre en el fragmento. Fuera: las pensadas para
# viajeros de EE. UU. y Reino Unido (embajadas, avisos, pasos con su embajada), las frases, las estafas (ya salen de
# `scams`) y los metadatos.
SAFETY_SECTIONS = {
    "emergency": "Emergencias",
    "healthcare": "Sanidad",
    "medications": "Medicamentos",
    "safety": "Seguridad",
    "cultural": "Costumbres",
    "connectivity": "Conectividad",
    "practical": "Datos prácticos",
    "hospitals": "Hospitales",
    "disasterResponse": "Catástrofes",
}
# Datos del JSON que no son contenido: coordenadas e ids (las URL se quitan por su valor).
SKIPPED_KEYS = {"id", "lat", "lng"}


def inline(value: Any) -> str:
    """Un valor del JSON en una línea: las listas unidas con «; » y los objetos como «clave: valor · clave: valor».
    Lo que queda vacío (nulos, URL, coordenadas, listas y objetos sin nada más) no sale."""
    if isinstance(value, dict):
        return " · ".join(f"{k}: {text}" for k, v in value.items() if k not in SKIPPED_KEYS and (text := inline(v)))
    if isinstance(value, list):
        return "; ".join(text for v in value if (text := inline(v)))
    if isinstance(value, bool):
        return "yes" if value else "no"
    if value is None or (isinstance(value, str) and value.startswith(("http://", "https://"))):
        return ""
    return str(value)


def json_text(value: Any) -> str:
    """Una sección de `safety` como texto: una línea por dato (o por elemento, si es una lista), sin llaves."""
    if not isinstance(value, dict):
        return "\n".join(text for v in (value if isinstance(value, list) else [value]) if (text := inline(v)))
    lines = []
    for k, v in value.items():
        if k in SKIPPED_KEYS:
            continue
        # Una lista de objetos (sustancias, protocolos): una línea por objeto, para que `split_long` pueda partir.
        items = v if isinstance(v, list) and all(isinstance(x, dict) for x in v) else [v]
        lines += [f"{k}: {text}" for x in items if (text := inline(x))]
    return "\n".join(lines)


def scam_text(scam: dict[str, Any]) -> str:
    """El texto de una estafa: su nombre, la descripción, dónde y cómo evitarla, y su gravedad y frecuencia. El cuerpo
    queda en inglés, sin traducir; las etiquetas, en español. Sin `id`, `tags` ni `sources` (no son contenido)."""
    lines = [
        scam["name"],
        scam["description"],
        f"Dónde: {scam['location']}",
        f"Cómo evitarla: {scam['avoidance']}",
        f"Gravedad: {scam['severity']} · Frecuencia: {scam['frequency']}",
    ]
    return "\n".join(lines)


def tabiji_card(parquet: str, title: str, url: str | None, country: str, city: str | None) -> dict[str, Any]:
    """La ficha que comparten todos los fragmentos de tabiji (como la de `leer_llamada` de clase): de terceros y no
    fiable (`trusted: false`, `PROYECTO.md` §9), con su país y su ciudad en español."""
    return {
        "source": f"general/tabiji/{parquet}",
        "folder": "general",
        "title": title,
        "url": url,
        "license": "CC BY 4.0",
        "official": False,
        "reviewed": True,
        "trusted": False,
        "audience": PUBLIC_AUDIENCE,
        "country": country,
        "city": city,
        **dict.fromkeys(COMPANY_FIELDS),
        "page": None,
    }


def read_parquet(path: Path, columns: str, order: str) -> list[tuple[Any, ...]]:
    """Las filas de un Parquet con DuckDB (`read_csv_auto` de `02_capa_semantica.py`, aquí `read_parquet`), siempre en
    el mismo orden."""
    with duckdb.connect() as con:
        return con.execute(f"SELECT {columns} FROM read_parquet(?) ORDER BY {order}", [path.as_posix()]).fetchall()


def read_scams(tabiji_dir: Path) -> list[dict[str, Any]]:
    """Una estafa de una de nuestras ciudades = un fragmento."""
    frags = []
    for city, url, scams in read_parquet(tabiji_dir / TABIJI_SCAMS, "city, url, scams", "city"):
        if city not in OUR_CITIES:
            continue
        city_es, country_es = OUR_CITIES[city]
        card = tabiji_card(TABIJI_SCAMS, f"tabiji · Estafas en {city_es} ({country_es})", url, country_es, city_es)
        for scam in json.loads(scams):
            frags.append({**card, "section": f"{city_es} › {scam['name']}", "text": scam_text(scam)})
    return frags


def read_safety(tabiji_dir: Path) -> list[dict[str, Any]]:
    """Una sección útil de `safety` de uno de nuestros países = un fragmento."""
    columns = ", ".join(["iso2", "stalenessWarnings", *SAFETY_SECTIONS])
    frags = []
    for iso2, warnings, *sections in read_parquet(tabiji_dir / TABIJI_SAFETY, columns, "iso2"):
        if iso2 not in OUR_COUNTRIES:
            continue
        country_es = OUR_COUNTRIES[iso2]
        url = json.loads(warnings)["checkUrl"]  # la ficha del país en tabiji.ai
        card = tabiji_card(TABIJI_SAFETY, f"tabiji · Seguridad en {country_es}", url, country_es, None)
        for name, raw in zip(SAFETY_SECTIONS.values(), sections, strict=True):
            # Como en TRAVEL-017: sin texto, nada; más de 320 palabras, se parte por líneas (`partir` de clase).
            text = json_text(json.loads(raw)) if raw is not None else ""
            if not text:
                continue
            for j, piece in enumerate(split_long(text)):
                section = f"{country_es} › {name}" + (f" ({j + 1})" if j else "")
                frags.append({**card, "section": section, "text": piece})
    return frags


def read_tabiji(tabiji_dir: Path) -> list[dict[str, Any]]:
    """Los fragmentos de tabiji, como `leer_llamada()` de clase: un lector propio con su ficha, que `build` pone detrás
    del Markdown. Primero las estafas y después `safety`, siempre en el mismo orden."""
    # Como `11_indice.py` cuando falta su entrada: se para antes de escribir nada.
    for parquet in (TABIJI_SCAMS, TABIJI_SAFETY):
        if not (tabiji_dir / parquet).exists():
            raise SystemExit(f"Falta {tabiji_dir / parquet}: se descarga desde su fila en rag/corpus/SOURCES.md")
    return read_scams(tabiji_dir) + read_safety(tabiji_dir)
