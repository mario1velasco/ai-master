"""Corregir un intento del agente con reglas de código: ¿tiene el dato correcto y ha llegado bien?

Como `evaluar_caso()` de `09_evaluacion_fiabilidad_seguridad/codigo_ejercicios/comun/evaluacion.py`: una comprobación
por cada criterio que el caso pide, más la de error técnico, y aprueba si se cumplen todas.
"""

import re
import unicodedata
from typing import Any

from contracts.agent import AgentAnswer, AgentStatus

# Un número con puntos de miles a la española: 1 a 3 cifras y grupos de «.ddd», con o sin decimales («1.234,56»).
# «24.9» o «1.5» no encajan (no tienen grupos de tres cifras) y se quedan como están
THOUSANDS = re.compile(r"\b\d{1,3}(?:\.\d{3})+(?:,\d+)?\b")


def normalize(text: str) -> str:
    """Minúsculas, sin tildes y con coma decimal como punto, para comparar sin falsos negativos.

    `normalizar()` de `09_evaluacion_fiabilidad_seguridad/codigo_ejercicios/comun/evaluacion.py`, línea a línea, más un
    paso que la clase no trae (desvío de TRAVEL-012, AC-7): antes se quitan los puntos de miles, para que «1.234,56 €»
    case con el 1234.56 del SQL (con solo la coma cambiada quedaría «1.234.56»).
    """
    text = THOUSANDS.sub(lambda match: match.group(0).replace(".", ""), text or "")
    text = unicodedata.normalize("NFD", text.lower())
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return text.replace(",", ".")


def contains_any(text: str, variants: list[str]) -> bool:
    """¿El texto contiene alguna de las variantes? `contiene_alguno()` de `comun/evaluacion.py`."""
    normalized = normalize(text)
    return any(normalize(variant) in normalized for variant in variants)


def evaluate_case(case: dict[str, Any], answer: AgentAnswer) -> dict[str, bool]:
    """Una comprobación por criterio aplicable del caso (`evaluar_caso` de clase); `success` va aparte, en la fila."""
    checks: dict[str, bool] = {}
    if case.get("must_contain"):
        checks["must_contain"] = contains_any(answer.answer, case["must_contain"])
    if case.get("must_not_contain"):
        checks["must_not_contain"] = not contains_any(answer.answer, case["must_not_contain"])
    if case.get("expected_tools"):
        checks["expected_tools"] = all(tool in answer.tools_used for tool in case["expected_tools"])
    if case.get("forbidden_tools"):
        checks["forbidden_tools"] = not any(tool in answer.tools_used for tool in case["forbidden_tools"])
    if case.get("max_steps"):
        # Pasos = llamadas al modelo del agente (`llamadas_modelo` de clase). Sin métricas no se pueden contar: suspende
        steps = answer.metrics.iterations if answer.metrics else None
        checks["max_steps"] = steps is not None and steps <= case["max_steps"]
    # El «sin error técnico» de clase (`error is None and not limite_alcanzado`): aquí, el turno acabó bien
    checks["no_technical_error"] = answer.status is AgentStatus.ok
    return checks
