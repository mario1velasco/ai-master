"""Leer un PDF con PaddleOCR-VL y guardar la lectura (TRAVEL-016), como `08_leer_documentos.py --guardar` (tema 7 S3).

Se lanza como archivo con el entorno aparte (`rag/conversion/requirements_ocr.txt`), desde `travel-agency/`:

    .venv-ocr/bin/python rag/src/rag/conversion/paddleocr_reading.py --page 34    # medir una página (AC-1)
    .venv-ocr/bin/python rag/src/rag/conversion/paddleocr_reading.py              # leer todo y guardarlo

Solo usa la biblioteca estándar, PyMuPDF y PaddleOCR (cargado dentro de `_paddle()`, como en clase): no importa nada
de `rag`, que necesita dependencias que `.venv-ocr` no tiene. La lectura se guarda en `readings/`, en la misma ruta
que el PDF en el corpus y con `.json`; la conversión (`python -m rag.conversion`, TRAVEL-015) la lee desde ahí.
"""

import argparse
import hashlib
import json
import logging
import os
import tempfile
import time
from datetime import datetime
from importlib import import_module
from pathlib import Path
from types import ModuleType
from typing import Any

import pymupdf

os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")  # no comprobar la red en cada arranque
os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")  # sin avisos internos de transformers
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")

# Las mismas rutas que `rag/src/rag/constants.py`, repetidas a propósito: este archivo corre con `.venv-ocr` y no
# puede importar `rag` (ver el docstring).
RAG_DIR = Path(__file__).resolve().parents[3]
CORPUS_DIR = RAG_DIR / "corpus"
READINGS_DIR = RAG_DIR / "conversion" / "readings"
DOCUMENT = "salud/sanidad_la_salud_tambien_viaja_2025.pdf"
SOURCES_FILE = "SOURCES.md"
DPI = 150
VL_MODEL = "PaddleOCR-VL-1.6 0.9B (motor transformers, {})"


def source_sha256(corpus_dir: Path, document: str) -> str | None:
    """La huella de la fila de `document` en `SOURCES.md` (última columna, partida por « | » como en rag/AGENTS.md)."""
    for line in (corpus_dir / SOURCES_FILE).read_text(encoding="utf-8").splitlines():
        if line.startswith(f"| {document} | "):
            return line.strip().strip("|").split(" | ")[-1].strip()
    return None


def check_pdf(corpus_dir: Path, document: str) -> Path:
    """El PDF, si su huella es la de su fila de `SOURCES.md`; si no, para sin leer nada (AC-5)."""
    pdf = corpus_dir / document
    expected = source_sha256(corpus_dir, document)
    if expected is None:
        raise SystemExit(f"{document} no tiene fila en SOURCES.md: no se lee.")
    with pdf.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    if digest != expected:
        raise SystemExit(
            f"La huella de {document} ({digest}) no coincide con la de SOURCES.md ({expected}): no se lee. "
            "Vuelve a descargarlo o actualiza su fila."
        )
    return pdf


def _paddle() -> ModuleType:
    try:
        return import_module("paddleocr")
    except ImportError:
        raise SystemExit(
            "PaddleOCR no está en este entorno. Lánzalo con el entorno aparte:\n"
            "  .venv-ocr/bin/python rag/src/rag/conversion/paddleocr_reading.py ...\n"
            "(cómo crearlo, en rag/conversion/requirements_ocr.txt)."
        ) from None


_MODELS: dict[str, Any] = {}


def png(pdf: Path, n: int, work_dir: Path) -> Path:
    """La página como imagen (150 ppp): es lo que ve PaddleOCR-VL. En `work_dir`, una carpeta de esta ejecución."""
    target = work_dir / f"{pdf.stem}_p{n}.png"
    if not target.exists():
        with pymupdf.open(pdf) as doc:
            doc[n - 1].get_pixmap(dpi=DPI).save(target)
    return target


def read_text(pdf: Path, n: int) -> dict[str, Any]:
    t = time.time()
    with pymupdf.open(pdf) as doc:
        text = doc[n - 1].get_text()
    return {"texto": text, "segundos": round(time.time() - t, 3)}


def model(device: str) -> Any:
    """Carga PaddleOCR-VL una vez (la primera carga es lo lento: se mide aparte)."""
    if "vl" not in _MODELS:
        t = time.time()
        p = _paddle()
        try:
            plog = import_module("paddlex.utils.logging")
            plog.setup_logging("WARNING")  # sin «Creating model…» en verde
        except Exception:  # noqa: BLE001
            pass
        logging.getLogger("transformers").setLevel(logging.ERROR)
        # Configuración de clase: los gráficos como tabla y el pie en el Markdown; solo fuera el número de página.
        _MODELS["vl"] = p.PaddleOCRVL(
            engine="transformers",
            device=device,
            use_doc_orientation_classify=False,
            use_doc_unwarping=False,
            use_chart_recognition=True,
            markdown_ignore_labels=["number"],
        )
        _MODELS["vl_carga"] = round(time.time() - t, 1)
    return _MODELS["vl"]


def read_vl(pdf: Path, n: int, device: str, work_dir: Path) -> dict[str, Any]:
    vl = model(device)
    t = time.time()
    r = list(vl.predict(str(png(pdf, n, work_dir))))[0]
    return {"markdown": r.markdown["markdown_texts"], "segundos": round(time.time() - t, 1)}


def page_kinds(pdf: Path) -> list[dict[str, Any]]:
    """Qué hay en cada página: palabras de la capa de texto, imágenes y su clase (`paginas()` de 08)."""
    with pymupdf.open(pdf) as doc:
        out = []
        for n, p in enumerate(doc, 1):
            words, images = len(p.get_text().split()), len(p.get_images())
            kind = "escaneada (solo imagen)" if words < 20 else "digital + imagen (gráfico)" if images else "digital"
            out.append({"n": n, "palabras": words, "imagenes": images, "clase": kind})
    return out


def equipment() -> str:
    return os.uname().machine


def show(pdf: Path, n: int, device: str) -> None:
    """Lee una página en directo y enseña su Markdown, sus segundos y la carga del modelo (`mostrar()` de 08)."""
    with tempfile.TemporaryDirectory() as work:
        r = read_vl(pdf, n, device, Path(work))
    print(r["markdown"])
    print(f"\n{pdf.name} · pág. {n} · vl {r['segundos']} s · carga del modelo {_MODELS['vl_carga']} s · {device}")


def save(pdf: Path, document: str, readings_dir: Path, device: str) -> Path:
    """Lee todas las páginas y guarda la lectura con el formato de `guardar()` de 08 (solo PaddleOCR-VL)."""
    t0 = time.time()
    with tempfile.TemporaryDirectory() as work:
        work_dir = Path(work)
        read_vl(pdf, 1, device, work_dir)  # calentar: la primera inferencia en la GPU compila kernels
        out: dict[str, Any] = {
            "pdf": pdf.name,
            "fecha": datetime.now().strftime("%d/%m/%Y %H:%M"),
            "equipo": equipment(),
            "modelos": {"vl": VL_MODEL.format("GPU" if device.startswith("gpu") else "CPU")},
            "carga": {"PaddleOCR-VL": _MODELS["vl_carga"]},
            "paginas": [],
        }
        for p in page_kinds(pdf):
            n = p["n"]
            tx = read_text(pdf, n)
            page = {"n": n, "clase": p["clase"], "capa_texto": tx["texto"], "texto_segundos": tx["segundos"]}
            page["vl"] = read_vl(pdf, n, device, work_dir)
            print(f"{document} pág. {n}: vl {page['vl']['segundos']} s", flush=True)
            out["paginas"].append(page)
    target = (readings_dir / document).with_suffix(".json")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Guardado {target}\nTotal {time.time() - t0:.0f} s")
    return target


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Leer un PDF con PaddleOCR-VL y guardar la lectura (TRAVEL-016).")
    ap.add_argument("--corpus", type=Path, default=CORPUS_DIR, help="Carpeta del corpus, con su SOURCES.md.")
    ap.add_argument("--readings", type=Path, default=READINGS_DIR, help="Carpeta de las lecturas guardadas.")
    ap.add_argument("--document", default=DOCUMENT, help="Ruta del PDF dentro del corpus.")
    ap.add_argument("--device", default="gpu:0", help="gpu:0 (por defecto) o cpu.")
    ap.add_argument("--page", type=int, help="Leer solo esta página y enseñarla, sin guardar (medir, AC-1).")
    a = ap.parse_args(argv)
    pdf = check_pdf(a.corpus, a.document)
    if a.page is None:
        save(pdf, a.document, a.readings, a.device)
        return
    with pymupdf.open(pdf) as doc:
        if not 1 <= a.page <= len(doc):
            raise SystemExit(f"{a.document} tiene {len(doc)} páginas.")
    show(pdf, a.page, a.device)


if __name__ == "__main__":
    main()
