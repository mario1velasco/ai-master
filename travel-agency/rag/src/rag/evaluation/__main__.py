"""Evaluar la búsqueda con un examen: `uv run python -m rag.evaluation` (desde `travel-agency/`).

Como `main()` de `07_llm_open_source/clase_03/DropLab_sesion_3/practica/sesion_2/14_evaluar_rag.py` con
`--parte recuperacion`: busca cada pregunta en cada etapa y enseña la tabla de aciertos, MRR y fallos. Guarda el
detalle en `exams/results/<examen>_<fecha>.json` (el `--guardar` de clase, con la fecha como text2sql y el agente).
Cómo se usa y qué significa cada cifra, en `README.md`.
"""

import argparse
import json
from datetime import datetime
from pathlib import Path

from rag.constants import INDEX_DIR
from rag.evaluation.exam import load_exam, view
from rag.evaluation.measure import (
    AUDIENCE,
    STAGES,
    print_category_breakdown,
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


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Examen de la búsqueda del RAG: Hit@5, MRR y Hit@20 por etapa.")
    parser.add_argument("--exam", choices=EXAMS, default="battery")
    parser.add_argument("--questions", nargs="*", help="Solo estas preguntas (ids).")
    parser.add_argument("--view", action="store_true", help="Enseñar el examen, sin buscar ni cargar modelos.")
    args = parser.parse_args(argv)

    exam = args.exam
    questions = load_exam(EXAMS_DIR / f"{exam}.json")
    if args.questions:
        questions = [question for question in questions if question["id"] in args.questions]
    if args.view:
        view(questions, exam)
        return
    print(f"🧪 Examen «{exam}»: {len(questions)} preguntas × {len(STAGES)} etapas")
    runs = run_stages(questions, INDEX_DIR)
    rows = stage_rows(runs)
    print_table(rows, len(questions))
    print_repeated_failures(runs)
    print_category_breakdown(runs, questions)

    now = datetime.now()
    saved = {
        "date": now.strftime("%d/%m/%Y %H:%M"),
        "exam": exam,
        "index_fingerprint": load_store(INDEX_DIR).fingerprint,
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
