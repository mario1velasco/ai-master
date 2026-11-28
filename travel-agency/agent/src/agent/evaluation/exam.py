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
