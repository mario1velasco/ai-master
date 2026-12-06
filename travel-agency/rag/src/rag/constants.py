"""Dónde guarda cada paso del RAG lo que produce y cómo se llaman sus archivos, en un solo sitio.

Cada paso lee lo que escribió el anterior: corpus → (lecturas OCR) → Markdown → fragmentos → índice. Con las rutas
aquí, un paso no puede escribir en una carpeta y el siguiente leer de otra. Solo `pathlib`: lo importa cualquier paso.
`conversion/paddleocr_reading.py` repite las suyas a propósito: corre con `.venv-ocr` y no puede importar `rag`.
"""

from pathlib import Path

# `travel-agency/rag/`: la carpeta de datos del RAG (corpus, Markdown, fragmentos e índice, fuera de git)
RAG_DIR = Path(__file__).resolve().parents[2]
# Los originales y su `SOURCES.md` (TRAVEL-014)
CORPUS_DIR = RAG_DIR / "corpus"
# Las lecturas guardadas de PaddleOCR-VL (TRAVEL-016): las escribe `paddleocr_reading.py` y las lee la conversión
READINGS_DIR = RAG_DIR / "conversion" / "readings"
# Conversión → troceo: un Markdown con front matter por documento (TRAVEL-015)
MARKDOWN_DIR = RAG_DIR / "markdown"
# Los Parquet de tabiji, que no pasan por la conversión: los lee el troceo (TRAVEL-018)
TABIJI_DIR = CORPUS_DIR / "general" / "tabiji"
# Troceo → indexación: un fragmento JSON por línea (TRAVEL-017 y 018)
CHUNKS_PATH = RAG_DIR / "chunks" / "chunks.jsonl"
# Indexación → búsqueda (TRAVEL-019)
INDEX_DIR = RAG_DIR / "index"

# El inventario del corpus, en `CORPUS_DIR`
SOURCES_FILE = "SOURCES.md"
# La carpeta del corpus con los documentos de la empresa (con cabecera, código y versión)
COMPANY_FOLDER = "empresa"

# Los tres archivos de un índice, en `INDEX_DIR`: los escribe `build_index` y los lee `load_store`
INDEX_VECTORS_FILE = "index.faiss"  # los vectores (FAISS), uno por fragmento
INDEX_CHUNKS_FILE = "chunks.jsonl"  # la copia de la ficha de cada fragmento, en el mismo orden que los vectores
INDEX_INFO_FILE = "info.json"  # modelo, dimensiones, fragmentos, segundos y huella; se escribe el último
