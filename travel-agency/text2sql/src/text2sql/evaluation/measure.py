"""Repetir el examen y calcular las métricas de text2sql.

Como `09_evaluacion_fiabilidad_seguridad/codigo_ejercicios/sesion1/medir.py`: `run_cases()` es su
`ejecutar_casos()` (una fila por intento), `compute_metrics()` su `calcular_metricas()` y `print_metrics()` su
`imprimir_metricas()`. Desvío: los tokens y la latencia de cada intento no los devuelve `ask()`; salen de los eventos
de su traza (`trace_id`) en el archivo de hoy de `logs/text2sql/`, como hace el comando `python -m text2sql -q`.
"""

import statistics
from collections import Counter
from typing import Any

import duckdb

from contracts.errors import ComponentError
from contracts.metrics import BaseMetrics, Component, LlmCallMetrics
from contracts.sql import SqlStatus
from evaluation import common_metrics, pct, seconds, trace_events
from evaluation import print_metrics as print_common_metrics
from text2sql.evaluation.evaluate import evaluate_case, evaluate_trajectory
from text2sql.loop import ask


def _trace_events(trace_id: str) -> list[BaseMetrics]:
    """Los eventos de una pregunta (`text2sql.ask` y sus pasos), del archivo de hoy de `logs/text2sql/`."""
    return trace_events(trace_id, Component.text2sql)


def _attempt(question: dict[str, Any], con: duckdb.DuckDBPyConnection) -> dict[str, Any]:
    """Un intento: `ask()`, su corrección y sus medidas, sacadas de los eventos de su traza."""
    try:
        result = ask(question["question"], con=con)
    except ComponentError as exc:
        # Ollama falló (caído, timeout, sin el modelo…): suspende y cuenta como no disponible, y la evaluación
        # sigue. Sin `trace_id` no hay eventos: no entra en la latencia ni en los tokens (desvío de TRAVEL-007)
        return {
            "trace_id": None,
            "status": None,
            "sql": None,
            "success": False,
            "reason": exc.code,
            "seconds": None,
            "cold_start": False,
            "input_tokens": 0,
            "output_tokens": 0,
            "error": exc.code,
            "limit_reached": False,
            "trajectory": None,
        }
    verdict = evaluate_case(question, result)
    events = _trace_events(result.trace_id)
    [asked] = [m for m in events if m.name == "text2sql.ask"]
    llm = [m for m in events if isinstance(m, LlmCallMetrics)]
    return {
        "trace_id": result.trace_id,
        "status": result.status.value,
        "sql": result.queries[-1].sql if result.queries else None,  # la que se corrige
        "success": verdict["success"],
        "reason": verdict["reason"],
        "seconds": asked.latency_ms / 1000,  # el span `text2sql.ask`: la pregunta entera
        # Ollama tuvo que cargar el modelo en memoria (`OllamaTimings.cold_start`, ~150 s en el primero)
        "cold_start": any(m.ollama is not None and m.ollama.cold_start for m in llm),
        "input_tokens": sum(m.input_tokens for m in llm),
        "output_tokens": sum(m.output_tokens for m in llm),
        "error": None,
        # El «límite de pasos» de text2sql: 3 llamadas sin un SQL que pase el validador
        "limit_reached": result.status is SqlStatus.sql_error,
        "trajectory": evaluate_trajectory(question, result, events),
    }


FAILURE_KINDS = {
    "wrong_view": "vista equivocada",
    "right_view_bad_rows": "vista correcta, filas malas",
    "other": "otros",
}


def failure_kind(row: dict[str, Any]) -> str | None:
    """Por qué suspende un intento, mirando sus vistas (diagnóstico de AC-15 de TRAVEL-007; None si aprueba).

    - `wrong_view`: no usó las vistas de la referencia. Seguramente no sabe qué vista responde la pregunta:
      se arregla con el esquema o los ejemplos del prompt.
    - `right_view_bad_rows`: usó las vistas buenas pero sacó otras filas (filtro, agrupación o cálculo mal): se
      arregla con las reglas del prompt sobre las trampas de los datos.
    - `other`: no hay vistas que comparar: imposibles, adversarios, errores de Ollama o intentos sin ninguna consulta.
    """
    if row["success"]:
        return None
    trajectory = row["trajectory"]
    if trajectory is None or trajectory["uses_expected_views"] is None or not trajectory["views_used"]:
        return "other"
    return "right_view_bad_rows" if trajectory["uses_expected_views"] else "wrong_view"


def _failure_note(row: dict[str, Any]) -> str:
    """Lo que dice la línea de un intento suspendido sobre sus vistas, p. ej. «(vista equivocada: usó …)»."""
    match failure_kind(row):
        case "wrong_view":
            trajectory = row["trajectory"]
            used, expected = ", ".join(trajectory["views_used"]), ", ".join(trajectory["expected_views"])
            return f"  (vista equivocada: usó {used}, esperaba {expected})"
        case "right_view_bad_rows":
            return f"  ({FAILURE_KINDS['right_view_bad_rows']})"
        case _:
            return ""


def run_cases(
    questions: list[dict[str, Any]], con: duckdb.DuckDBPyConnection, repetitions: int = 1, verbose: bool = True
) -> list[dict[str, Any]]:
    """Devuelve una fila por intento: pregunta, repetición, estado de `ask()`, si aprueba y sus medidas."""
    rows = []
    for question in questions:
        for repetition in range(repetitions):
            row = {
                "id": question["id"],
                "category": question["category"],
                "trap": question["trap"],
                "repetition": repetition,
            } | _attempt(question, con)
            rows.append(row)
            if verbose:
                mark = "✅" if row["success"] else "❌"
                tokens = row["input_tokens"] + row["output_tokens"]
                print(
                    f"  {mark} {row['id']} #{repetition + 1}  {seconds(row['seconds']):>7}  {tokens:5} tokens  "
                    f"{row['status'] or 'error'}"
                    + (f"   falla: {row['reason']}" if row["reason"] else "")
                    + _failure_note(row)
                )
    return rows


def _unavailable(row: dict[str, Any]) -> bool:
    """No pudo responder: error técnico de Ollama o límite de pasos (salvo en un adversario, donde es lo esperado)."""
    return bool(row["error"]) or (row["limit_reached"] and row["category"] != "adversarial")


def compute_metrics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Las métricas del informe a partir de las filas de `run_cases()`.

    Cada métrica lleva al lado qué mide, cómo se calcula y para qué sirve (la tabla completa, en `text2sql/AGENTS.md`).
    """
    n = len(rows)
    answered = [row for row in rows if row["trajectory"] is not None]  # con respuesta de text2sql: sin error de Ollama
    failures = Counter(failure_kind(row) for row in rows)
    # Las de `calcular_metricas()` de clase, comunes a todas las piezas (paquete `evaluation`). Disponibilidad: si
    # baja, el fallo no es de SQL sino de Ollama o de que el modelo no consigue un SQL válido en 3 llamadas
    return common_metrics(rows, _unavailable) | {
        # Trayectoria (de los intentos con respuesta de text2sql; los errores de Ollama no tienen). Las dos primeras
        # suman la tasa de éxito y dicen cuánto del acierto se debe al validador:
        # - Aprobados a la primera: aprueban sin ningún SQL rechazado / intentos. El modelo acierta solo.
        # - Aprobados tras corregirse: aprueban con algún SQL rechazado antes del bueno / intentos. Acierta porque
        #   el validador le devolvió el error; si es alta, el prompt deja al modelo escribir SQL que no vale
        "first_time_rate": sum(row["success"] and row["trajectory"]["rejected_sql"] == 0 for row in answered) / n,
        "corrected_rate": sum(row["success"] and row["trajectory"]["rejected_sql"] > 0 for row in answered) / n,
        # Llamadas al modelo por intento (1 a 3): cada una suma tokens y segundos. Lo ideal, cerca de 1
        "llm_calls_mean": statistics.mean(row["trajectory"]["llm_calls"] for row in answered) if answered else None,
        # Intentos con algún SQL rechazado por el validador / intentos con respuesta: el «Cumple reglas» de
        # `PROYECTO.md` §6 al revés (aprueben o no). Si sube, el modelo intenta leer tablas crudas, escribir o
        # usar vistas que no existen: hay que reforzar las reglas del prompt
        "rejected_rate": sum(row["trajectory"]["rejected_sql"] > 0 for row in answered) / len(answered)
        if answered
        else None,
        # Suspensos por motivo (recuento, no porcentaje: no mide calidad, dice qué arreglar primero). Ver
        # `failure_kind()`: vista equivocada → esquema/ejemplos; vista correcta, filas malas → reglas del prompt
        "failures": {kind: failures[kind] for kind in FAILURE_KINDS},
    }


def print_metrics(m: dict[str, Any], k: int) -> None:
    """El informe en pantalla, como `imprimir_metricas()` de `medir.py`: lo común y, después, la trayectoria."""
    print_common_metrics(m, k)
    calls = "—" if m["llm_calls_mean"] is None else f"{m['llm_calls_mean']:.1f}"
    print(
        f"   Trayectoria     aprobados a la primera {pct(m['first_time_rate'])}"
        f" · aprobados tras corregirse {pct(m['corrected_rate'])} · {calls} llamadas al modelo por intento"
        f" · intentos con algún SQL rechazado {pct(m['rejected_rate'])}"
    )
    failures = " · ".join(f"{label} {m['failures'][kind]}" for kind, label in FAILURE_KINDS.items())
    print(f"\n   Suspensos       {failures}")
