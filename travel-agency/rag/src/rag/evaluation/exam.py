"""El examen: preguntas escritas a mano, cada una con su categoría y dónde está su respuesta (`sources`).

Como `examen/examen_rag.json` de `07_llm_open_source/clase_03/DropLab_sesion_3/practica/sesion_2/14_evaluar_rag.py`
(`id`, `tipo`, `pregunta`, `fuentes`), con los campos en inglés: `id`, `category`, `question` y `sources`.
"""

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from rag.evaluation.evaluate import comparable


def index_sources(chunks: list[dict[str, Any]]) -> set[str]:
    """Todas las fuentes que se pueden esperar con este índice: el nombre de cada archivo y, si tiene páginas,
    «archivo#página» de cada página que abarca (las formas que entiende `matches`)."""
    sources = set()
    for chunk in chunks:
        file_name = Path(chunk["source"]).name
        sources.add(file_name)
        if chunk.get("page") is not None:
            last_page = chunk.get("last_page") or chunk["page"]
            sources.update(f"{file_name}#{page}" for page in range(chunk["page"], last_page + 1))
    return sources


def file_passages(chunks: list[dict[str, Any]]) -> dict[str, list[str]]:
    """La cita y el texto de los fragmentos de cada archivo, listos para buscar una frase (lo que mira `matches` con
    «archivo#texto»)."""
    passages: dict[str, list[str]] = defaultdict(list)
    for chunk in chunks:
        passages[Path(chunk["source"]).name].append(comparable(f"{chunk['citation']}\n{chunk['text']}"))
    return passages


def load_exam(path: Path, chunks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Las preguntas del examen (la lectura de `evaluar_recuperacion` de clase).

    Un examen mal escrito se para aquí, antes de buscar (`ValueError` con el id y el motivo, como `load_exam` de
    text2sql): un id repetido mezclaría los puestos de dos preguntas, y una fuente que no está en el índice (`chunks`,
    sus fichas) no se encontraría nunca y contaría como un fallo de la búsqueda. Una fuente «archivo#texto» está en el
    índice si algún fragmento de ese archivo contiene la frase.
    """
    questions: list[dict[str, Any]] = json.loads(path.read_text(encoding="utf-8"))
    known_sources = index_sources(chunks)
    passages_by_file = file_passages(chunks)
    seen_ids: set[str] = set()
    for question in questions:
        if question["id"] in seen_ids:
            raise ValueError(f"{question['id']}: id repetido")
        seen_ids.add(question["id"])
        for source in question["sources"]:
            file_name, _, detail = source.partition("#")
            if detail and not detail.isdigit():
                found = any(comparable(detail) in passage for passage in passages_by_file.get(file_name, []))
            else:
                found = source in known_sources
            if not found:
                raise ValueError(f"{question['id']}: la fuente {source} no está en el índice")
    return questions


def view(questions: list[dict[str, Any]], exam: str) -> None:
    """Cada pregunta con su categoría y sus fuentes esperadas, sin buscar ni cargar modelos.

    Como `view()` de la evaluación de text2sql (el `ver()` de `04_examen.py`): sirve para revisar el examen antes de
    medir.
    """
    print(f"Examen «{exam}»: {len(questions)} preguntas con sus fuentes esperadas, sin buscar")
    for question in questions:
        # Una fuera de tema (TRAVEL-021) no tiene fuentes: nada del corpus la responde
        sources = f"fuentes {', '.join(question['sources'])}" if question["sources"] else "sin fuentes"
        print(f"\n[{question['id']}] {question['category']} · {sources}")
        print(f"     {question['question']}")
