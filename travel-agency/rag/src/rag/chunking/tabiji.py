"""El lector de tabiji (`rag/corpus/general/tabiji/`, Parquet), TRAVEL-018: un fragmento por idea, con su ficha.

Como `leer_llamada()` de `10_corpus.py` del tema 7 S2: un lector propio de datos que no son documentos; `build` pone
sus fragmentos detrás del Markdown.
"""

import json
from pathlib import Path
from typing import Any

import duckdb

from rag.chunking.common import COMPANY_FIELDS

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
TABIJI_SCAMS = "tabiji_scams.parquet"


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


def read_tabiji(tabiji_dir: Path) -> list[dict[str, Any]]:
    """Los fragmentos de tabiji, leídos de sus Parquet con DuckDB (`read_csv_auto` de `02_capa_semantica.py`, aquí
    `read_parquet`), como `leer_llamada()` de clase: un lector propio con su ficha, que `build` pone detrás."""
    path = tabiji_dir / TABIJI_SCAMS
    rows = (
        duckdb.connect()
        .execute(f"SELECT city, url, scams FROM read_parquet('{path.as_posix()}') ORDER BY city")
        .fetchall()
    )
    frags = []
    for city, url, scams in rows:
        if city not in OUR_CITIES:
            continue
        city_es, country_es = OUR_CITIES[city]
        for scam in json.loads(scams):
            frags.append(
                {
                    "source": f"general/tabiji/{TABIJI_SCAMS}",
                    "folder": "general",
                    "title": f"tabiji · Estafas en {city_es} ({country_es})",
                    "url": url,
                    "license": "CC BY 4.0",
                    "official": False,
                    "reviewed": True,
                    **dict.fromkeys(COMPANY_FIELDS),
                    "section": f"{city_es} › {scam['name']}",
                    "page": None,
                    "text": scam_text(scam),
                }
            )
    return frags
