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
