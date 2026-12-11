"""Evaluar la búsqueda con un examen: `uv run python -m rag.evaluation` (desde `travel-agency/`).

Como `main()` de `07_llm_open_source/clase_03/DropLab_sesion_3/practica/sesion_2/14_evaluar_rag.py` con
`--parte recuperacion`: busca cada pregunta en cada etapa y enseña la tabla de aciertos, MRR y fallos. Guarda el
detalle en `exams/results/<examen>_<fecha>.json` (el `--guardar` de clase, con la fecha como text2sql y el agente).
Cómo se usa y qué significa cada cifra, en `README.md`.
"""

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from contracts.errors import ComponentError
from rag.constants import INDEX_DIR
from rag.evaluation.exam import load_exam, view
from rag.evaluation.measure import (
    AUDIENCE,
    DEFAULT_STAGES,
    STAGES,
    STAGES_BY_NAME,
    is_off_topic,
    print_category_breakdown,
    print_off_topic_scores,
    print_repeated_failures,
    print_table,
    question_rows,
    run_stages,
    stage_rows,
)
from rag.retrieval.search import TOP_K
from rag.retrieval.store import load_store

EXAMS_DIR = Path(__file__).with_name("exams")
RESULTS_DIR = EXAMS_DIR / "results"
EXAMS = ["battery", "final_test"]  # batería (para ajustar) y prueba final (reservada: solo para medir)


def results_path(exam: str, now: datetime) -> Path:
    """El archivo de la medida: examen y fecha. Si ya existe (dos medidas en el mismo segundo), otro número
    (`_results_path` de la evaluación del agente): nunca se pisa una medida anterior."""
    stem = f"{exam}_{now:%Y-%m-%d_%H%M%S}"
    path, number = RESULTS_DIR / f"{stem}.json", 2
    while path.exists():
        path, number = RESULTS_DIR / f"{stem}_{number}.json", number + 1
    return path


def index_chunking(chunks: list[dict[str, Any]]) -> dict[str, int] | None:
    """Con qué tamaño y solape se trocearon los Markdown del índice medido (TRAVEL-022): lo llevan sus fragmentos.
    Un índice de antes de TRAVEL-022 no lo dice: None."""
    chunked = next((chunk for chunk in chunks if chunk.get("chunk_size")), None)
    if chunked is None:
        return None
    return {"chunk_size": chunked["chunk_size"], "chunk_overlap": chunked["chunk_overlap"]}


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Examen de la búsqueda del RAG: Hit@5, MRR y Hit@20 por etapa.")
    parser.add_argument("--exam", choices=EXAMS, default="battery")
    parser.add_argument("--questions", nargs="*", help="Solo estas preguntas (ids).")
    parser.add_argument(
        "--stages",
        nargs="+",
        choices=list(STAGES_BY_NAME),
        help="Solo estas etapas (por defecto, el híbrido, + mMiniLM, + hs y + Horizon).",
    )
    parser.add_argument("--view", action="store_true", help="Enseñar el examen, sin buscar ni cargar modelos.")
    args = parser.parse_args(argv)

    exam = args.exam
    # El índice, antes que los modelos: sin él, para enseguida (como `python -m rag.retrieval`), sin traza. Sus fichas
    # sirven para comprobar las fuentes del examen; leerlo no carga ningún modelo
    try:
        store = load_store(INDEX_DIR)
    except ComponentError as exc:
        print(f"[ERROR] {exc.code}: {exc.message}", file=sys.stderr)
        raise SystemExit(1) from None
    try:
        questions = load_exam(EXAMS_DIR / f"{exam}.json", store.chunks)
    except ValueError as exc:  # Como el «[ERROR] examen …» de text2sql: qué pregunta y por qué, sin traza
        print(f"[ERROR] examen {exam}: {exc}", file=sys.stderr)
        raise SystemExit(1) from None
    if args.questions:
        questions = [question for question in questions if question["id"] in args.questions]
    if args.view:
        view(questions, exam)
        return
    # Las etapas pedidas, siempre en el orden de `STAGES` (de la más sencilla a la más completa)
    stages = [stage for stage in STAGES if stage.name in (args.stages or DEFAULT_STAGES)]
    print(f"🧪 Examen «{exam}»: {len(questions)} preguntas × {len(stages)} etapas")
    runs = run_stages(questions, INDEX_DIR, stages)
    rows = stage_rows(runs)
    off_topic_count = sum(is_off_topic(question) for question in questions)
    print_table(rows, len(questions) - off_topic_count, off_topic_count)
    print_repeated_failures(runs)
    print_category_breakdown(runs, questions)
    print_off_topic_scores(rows)

    now = datetime.now()
    saved = {
        "date": now.strftime("%d/%m/%Y %H:%M"),
        "exam": exam,
        "index_fingerprint": store.fingerprint,
        "chunking": index_chunking(store.chunks),
        "audience": AUDIENCE,
        "k": TOP_K,
        "stages": rows,
        "questions": question_rows(questions, runs),
    }
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    path = results_path(exam, now)
    path.write_text(json.dumps(saved, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n💾 Detalle guardado en {path}")


if __name__ == "__main__":
    main()
