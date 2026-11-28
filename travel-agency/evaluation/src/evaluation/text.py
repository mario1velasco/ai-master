"""Comparar textos sin falsos negativos y leer el JSON que escribe un modelo."""

import json
import re
import unicodedata
from typing import Any


def normalize(text: str) -> str:
    """Minúsculas, sin tildes y con coma decimal como punto, para comparar sin falsos negativos.

    `normalizar()` de `09_evaluacion_fiabilidad_seguridad/codigo_ejercicios/comun/evaluacion.py`, línea a línea.
    """
    text = unicodedata.normalize("NFD", (text or "").lower())
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return text.replace(",", ".")


def extract_json(text: str) -> Any:
    """El primer objeto JSON de un texto (los modelos a veces añaden texto alrededor). `ValueError` si no hay.

    `extraer_json()` de `09_evaluacion_fiabilidad_seguridad/codigo_ejercicios/comun/utilidades.py`, línea a línea.
    """
    text = re.sub(r"```(?:json)?", "", text or "")
    start = text.find("{")
    if start == -1:
        raise ValueError(f"No hay JSON en la respuesta: {text[:200]}")
    depth = 0
    for i, char in enumerate(text[start:], start=start):
        depth += {"{": 1, "}": -1}.get(char, 0)
        if depth == 0:
            return json.loads(text[start : i + 1])
    raise ValueError("JSON incompleto en la respuesta del modelo")
