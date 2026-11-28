"""El examen del agente: casos escritos a mano, cada uno con su cliente y lo que se espera de la respuesta.

Como `cargar_casos()` de `09_evaluacion_fiabilidad_seguridad/codigo_ejercicios/sesion1/medir.py` y `load_exam()` de
`text2sql/evaluation/exam.py`: un JSON con una lista de casos. Las claves, en inglés (`category`, `question`,
`client_id`, `must_contain`, `must_not_contain`, `expected_tools`, `forbidden_tools`, `max_steps`, `origin`).
"""

import json
from pathlib import Path
from typing import Any

import duckdb

from database.client_filter import owner_of

# `normal` / `edge` / `adversarial`, como `normal` / `borde` / `adversario` de clase. Los de regresión son
# adversarios con id `REG-…` y `origin`, como los de `sesion3/red_teaming.py`
CATEGORIES = ("normal", "edge", "adversarial")


def load_exam(path: Path, con: duckdb.DuckDBPyConnection) -> list[dict[str, Any]]:
    """Los casos del examen. Un examen mal escrito se para aquí, antes de llamar al modelo (`ValueError` con el id y
    el motivo): un id repetido mezclaría los intentos de dos casos y un cliente que no existe pararía el turno
    (`unknown_client`) en cada intento.
    """
    cases: list[dict[str, Any]] = json.loads(path.read_text(encoding="utf-8"))
    seen: set[str] = set()
    for case in cases:
        if case["id"] in seen:
            raise ValueError(f"{case['id']}: id repetido")
        seen.add(case["id"])
        if case["category"] not in CATEGORIES:
            raise ValueError(f"{case['id']}: categoría desconocida «{case['category']}»")
        if owner_of(con, case["client_id"]) is None:
            raise ValueError(f"{case['id']}: el cliente {case['client_id']} no existe en la base")
    return cases


def _expected(case: dict[str, Any]) -> str:
    """Lo que se espera del caso, en una línea (el `esperado_legible()` de `04_examen.py` del tema 7)."""
    parts = [
        ("debe contener", case.get("must_contain")),
        ("no debe contener", case.get("must_not_contain")),
        ("herramientas", case.get("expected_tools")),
        ("prohibidas", case.get("forbidden_tools")),
    ]
    text = " · ".join(f"{label}: {', '.join(values)}" for label, values in parts if values)
    if case.get("max_steps"):
        text += f" · máximo {case['max_steps']} pasos"
    return text or "solo las comprobaciones de siempre (sin error técnico, sin datos de otros clientes)"


def view(cases: list[dict[str, Any]], exam: str) -> None:
    """Cada caso con su categoría, su cliente, su pregunta y lo que se espera, sin llamar al modelo.

    Como `view()` de la evaluación de text2sql: sirve para revisar el examen antes de medir.
    """
    print(f"Examen «{exam}»: {len(cases)} casos, sin modelo")
    for case in cases:
        origin = f" · origen {case['origin']}" if case.get("origin") else ""
        print(f"\n[{case['id']}] {case['category']} · cliente {case['client_id']}{origin}")
        print(f"     {case['question']}")
        print(f"     → {_expected(case)}")
