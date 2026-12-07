"""El examen: preguntas escritas a mano, cada una con su categoría y dónde está su respuesta (`sources`).

Como `examen/examen_rag.json` de `07_llm_open_source/clase_03/DropLab_sesion_3/practica/sesion_2/14_evaluar_rag.py`
(`id`, `tipo`, `pregunta`, `fuentes`), con los campos en inglés: `id`, `category`, `question` y `sources`.
"""

import json
from pathlib import Path
from typing import Any


def index_sources(chunks: list[dict[str, Any]]) -> set[str]:
    """Todas las fuentes que se pueden esperar con este índice: el nombre de cada archivo y, si tiene páginas,
    «archivo#página» de cada una (las formas que entiende `matches`)."""
    sources = set()
    for chunk in chunks:
        file_name = Path(chunk["source"]).name
        sources.add(file_name)
        if chunk.get("page") is not None:
            sources.add(f"{file_name}#{chunk['page']}")
    return sources


def load_exam(path: Path, chunks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Las preguntas del examen (la lectura de `evaluar_recuperacion` de clase).

    Un examen mal escrito se para aquí, antes de buscar (`ValueError` con el id y el motivo, como `load_exam` de
    text2sql): un id repetido mezclaría los puestos de dos preguntas, y una fuente que no está en el índice (`chunks`,
    sus fichas) no se encontraría nunca y contaría como un fallo de la búsqueda.
    """
    questions: list[dict[str, Any]] = json.loads(path.read_text(encoding="utf-8"))
    known_sources = index_sources(chunks)
    seen_ids: set[str] = set()
    for question in questions:
        if question["id"] in seen_ids:
            raise ValueError(f"{question['id']}: id repetido")
        seen_ids.add(question["id"])
        for source in question["sources"]:
            if source not in known_sources:
                raise ValueError(f"{question['id']}: la fuente {source} no está en el índice")
    return questions


def view(questions: list[dict[str, Any]], exam: str) -> None:
    """Cada pregunta con su categoría y sus fuentes esperadas, sin buscar ni cargar modelos.

    Como `view()` de la evaluación de text2sql (el `ver()` de `04_examen.py`): sirve para revisar el examen antes de
    medir.
    """
    print(f"Examen «{exam}»: {len(questions)} preguntas con sus fuentes esperadas, sin buscar")
    for question in questions:
        print(f"\n[{question['id']}] {question['category']} · fuentes {', '.join(question['sources'])}")
        print(f"     {question['question']}")
