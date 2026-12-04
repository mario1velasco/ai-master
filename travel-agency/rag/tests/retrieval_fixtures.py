"""Datos y modelos falsos de los tests del índice y la búsqueda (TRAVEL-019).

Ningún test carga bge-m3 ni un reranker de verdad (tardarían y piden descargas): como el Qwen falso de text2sql, se
sustituye la función que carga cada modelo por un falso determinista con la misma interfaz. Todo lo demás (FAISS,
BM25, RRF…) corre de verdad.
"""

import json
import re
import unicodedata
import zlib
from pathlib import Path
from typing import Any

import numpy as np

DIMENSIONS = 64


def words(text: str) -> list[str]:
    """Las palabras de un texto, en minúscula y sin tildes."""
    plain = "".join(c for c in unicodedata.normalize("NFD", text.lower()) if unicodedata.category(c) != "Mn")
    return re.findall(r"[a-z0-9]+", plain)


class FakeEncoder:
    """Hace de `SentenceTransformer`: cada palabra suma 1 en una posición fija del vector (su crc32), así dos textos
    con las mismas palabras quedan cerca. Siempre da lo mismo."""

    def encode(self, sentences: list[str], **_: Any) -> np.ndarray:
        vectors = np.zeros((len(sentences), DIMENSIONS), dtype=np.float32)
        for row, sentence in enumerate(sentences):
            vectors[row, DIMENSIONS - 1] = 0.01  # un texto sin palabras no queda en cero
            for word in words(sentence):
                vectors[row, zlib.crc32(word.encode()) % (DIMENSIONS - 1)] += 1
        return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)


def fragment(chunk_id: int, source: str, section: str, text: str, **card: Any) -> dict[str, Any]:
    """Un fragmento con todos los campos de `chunks.jsonl` (TRAVEL-017 y 018); `card` cambia los que haga falta."""
    title = card.pop("title", Path(source).stem)
    base: dict[str, Any] = {
        "source": source,
        "folder": source.split("/")[0],
        "title": title,
        "url": None,
        "license": "CC BY 4.0",
        "official": True,
        "reviewed": True,
        "trusted": True,
        "code": None,
        "version": None,
        "valid_from": None,
        "owner": None,
        "key": None,
        "status": None,
        "section": section,
        "page": None,
        "text": text,
        "citation": f"{Path(source).name} · {section}",
        "id": chunk_id,
    }
    base.update(card)
    base["indexed_text"] = f"{base['title']} · {section}\n{text}"
    return base


CHUNKS = [
    fragment(
        0,
        "leyes/reglamento_ce_261_2004.pdf",
        "Artículo 7",
        "Derecho a compensación: los pasajeros recibirán 250 euros por vuelos de 1500 kilómetros o menos.",
        page=4,
        citation="reglamento_ce_261_2004.pdf · pág. 4",
    ),
    fragment(
        1,
        "salud/sanidad_la_salud_tambien_viaja_2025.pdf",
        "Vacunas",
        "Antes de viajar consulte en un centro de vacunación internacional qué vacunas necesita.",
        page=12,
        citation="sanidad_la_salud_tambien_viaja_2025.pdf · pág. 12",
    ),
    fragment(
        2,
        "empresa/atencion/atencion_cliente.md",
        "Canales y horarios",
        "Teléfono de atención al cliente de lunes a viernes de 9:00 a 20:00.",
        license="Apache 2.0 (nuestros)",
        official=False,
        code="ATE-CLI-01",
        version="1",
        key="ATE-CLI-01 v1",
        status="vigente",
    ),
    fragment(
        3,
        "general/tabiji/tabiji_scams.parquet",
        "París › Taxi scam",
        "Unlicensed taxi drivers at the airport charge tourists triple fares.",
        title="tabiji · Estafas en París (Francia)",
        official=False,
        trusted=False,
        country="Francia",
        city="París",
    ),
]


def write_chunks(path: Path, chunks: list[dict[str, Any]] = CHUNKS) -> Path:
    """Escribe un `chunks.jsonl` como el de `python -m rag.chunking`."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(c, ensure_ascii=False) + "\n" for c in chunks), encoding="utf-8")
    return path
