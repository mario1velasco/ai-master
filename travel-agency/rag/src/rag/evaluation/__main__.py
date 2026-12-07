"""Evaluar la búsqueda con un examen: `uv run python -m rag.evaluation` (desde `travel-agency/`).

Como `main()` de `07_llm_open_source/clase_03/DropLab_sesion_3/practica/sesion_2/14_evaluar_rag.py` con
`--parte recuperacion`: busca cada pregunta en cada etapa y enseña la tabla de aciertos, MRR y fallos. Cómo se usa y
qué significa cada cifra, en `README.md`.
"""

import argparse
from pathlib import Path

from rag.constants import INDEX_DIR
from rag.evaluation.exam import load_exam
from rag.evaluation.measure import (
    STAGES,
    print_category_breakdown,
    print_repeated_failures,
    print_table,
    run_stages,
    stage_rows,
)

EXAMS_DIR = Path(__file__).with_name("exams")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Examen de la búsqueda del RAG: Hit@5, MRR y Hit@20 por etapa.")
    parser.parse_args(argv)

    exam = "battery"
    questions = load_exam(EXAMS_DIR / f"{exam}.json")
    print(f"🧪 Examen «{exam}»: {len(questions)} preguntas × {len(STAGES)} etapas")
    runs = run_stages(questions, INDEX_DIR)
    print_table(stage_rows(runs), len(questions))
    print_repeated_failures(runs)
    print_category_breakdown(runs, questions)


if __name__ == "__main__":
    main()
