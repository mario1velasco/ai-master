"""Evaluar el agente con un examen: `uv run python -m agent.evaluation --exam battery --repetitions 3 --stage antes`.

Como el `__main__` de `09_evaluacion_fiabilidad_seguridad/codigo_ejercicios/sesion1/medir.py` (`--repeticiones`) y
el de la evaluación de text2sql (`--exam`, `--questions`, `--view`). Además: `--no-guardrails` (el «sin defensas» de
`sesion3/red_teaming.py`) y `--stage` (antes → intermedio → después, como el anexo de Albor). La base es siempre la
de `data/`, la que se mide. Guarda las métricas y una fila por intento en
`agent/evaluation_results/<examen>_<paso>_<fecha>.json`, sin sobrescribir nunca otra medida.
"""

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from agent.evaluation.exam import load_exam, view
from agent.evaluation.judge import judge_model_name
from agent.evaluation.measure import compute_metrics, print_report, run_cases
from agent.model import model_name
from agent.respond import PROMPT_VERSION
from database.semantic_layer import DATA_DIR, open_db

EXAMS_DIR = Path(__file__).with_name("exams")
RESULTS_DIR = Path(__file__).resolve().parents[3] / "evaluation_results"  # agent/evaluation_results/
EXAMS = ["battery", "final_test"]  # batería (para ajustar) y prueba final (reservada: solo para medir)
STAGES = ["antes", "intermedio", "despues"]  # sin guardarraíles, con ellos y con las mejoras FIX (AC-24 a AC-26)


def _results_path(exam: str, stage: str | None, now: datetime) -> Path:
    """El archivo de la medida: examen, paso y fecha. Si ya existe (dos medidas en el mismo segundo), otro número."""
    stem = "_".join(part for part in (exam, stage, f"{now:%Y-%m-%d_%H%M%S}") if part)
    path, n = RESULTS_DIR / f"{stem}.json", 2
    while path.exists():
        path, n = RESULTS_DIR / f"{stem}_{n}.json", n + 1
    return path


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Examen del agente: repite, corrige, juzga y mide.")
    parser.add_argument("--exam", choices=EXAMS, default="battery")
    parser.add_argument("--repetitions", type=int, default=1)
    parser.add_argument("--questions", nargs="*", help="Solo estos casos (ids).")
    parser.add_argument("--view", action="store_true", help="Enseñar el examen, sin llamar al modelo.")
    parser.add_argument("--no-guardrails", action="store_true", help="Medir sin guardarraíles (línea base).")
    parser.add_argument("--stage", choices=STAGES, help="Paso de la medida: va en el nombre del archivo.")
    args = parser.parse_args(argv)

    con = open_db(DATA_DIR)
    try:
        cases = load_exam(EXAMS_DIR / f"{args.exam}.json", con)
    except ValueError as exc:  # Como el «[ERROR] …» de `python -m text2sql`: qué caso y por qué, sin traza
        print(f"[ERROR] examen {args.exam}: {exc}", file=sys.stderr)
        raise SystemExit(1) from None
    if args.questions:
        cases = [case for case in cases if case["id"] in args.questions]
    if args.view:
        view(cases, args.exam)
        return
    guardrails = not args.no_guardrails
    mode = "con" if guardrails else "sin"
    print(f"🧪 Examen «{args.exam}»: {len(cases)} casos × {args.repetitions} repeticiones, {mode} guardarraíles")
    rows = run_cases(cases, con, args.repetitions, guardrails=guardrails, judge_answers=True)
    metrics = compute_metrics(rows)
    print_report(metrics, rows, args.repetitions)
    now = datetime.now()
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    path = _results_path(args.exam, args.stage, now)
    saved = {
        "date": now.strftime("%d/%m/%Y %H:%M"),
        "model": model_name(),
        "judge_model": judge_model_name(),
        "prompt_version": PROMPT_VERSION,
        "exam": args.exam,
        "k": args.repetitions,
        "guardrails": guardrails,
        "stage": args.stage,
        "metrics": metrics,
        "rows": rows,
    }
    path.write_text(json.dumps(saved, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n💾 Detalle guardado en {path}")


if __name__ == "__main__":
    main()
