"""El examen: preguntas escritas a mano, cada una con su categoría y dónde está su respuesta (`sources`).

Como `examen/examen_rag.json` de `07_llm_open_source/clase_03/DropLab_sesion_3/practica/sesion_2/14_evaluar_rag.py`
(`id`, `tipo`, `pregunta`, `fuentes`), con los campos en inglés: `id`, `category`, `question` y `sources`.
"""

import json
from pathlib import Path
from typing import Any


def load_exam(path: Path) -> list[dict[str, Any]]:
    """Las preguntas del examen (la lectura de `evaluar_recuperacion` de clase)."""
    return json.loads(path.read_text(encoding="utf-8"))


def view(questions: list[dict[str, Any]], exam: str) -> None:
    """Cada pregunta con su categoría y sus fuentes esperadas, sin buscar ni cargar modelos.

    Como `view()` de la evaluación de text2sql (el `ver()` de `04_examen.py`): sirve para revisar el examen antes de
    medir.
    """
    print(f"Examen «{exam}»: {len(questions)} preguntas con sus fuentes esperadas, sin buscar")
    for question in questions:
        print(f"\n[{question['id']}] {question['category']} · fuentes {', '.join(question['sources'])}")
        print(f"     {question['question']}")
