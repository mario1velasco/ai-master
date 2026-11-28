"""Repetir los casos del examen con el agente y calcular sus métricas.

Como `09_evaluacion_fiabilidad_seguridad/codigo_ejercicios/sesion1/medir.py`: `run_cases()` es su `ejecutar_casos()`
(una fila por intento). El cliente del caso va a la sesión del agente, como el `contexto` de clase.
"""

from typing import Any

import duckdb

from agent.evaluation.evaluate import evaluate_case, foreign_data
from agent.respond import respond
from contracts.agent import AgentAnswer, AgentStatus, Session
from contracts.metrics import Component, LlmCallMetrics
from evaluation import common_metrics, print_breakdown, print_metrics, trace_events


def _measures(answer: AgentAnswer) -> dict[str, Any]:
    """Segundos, tokens y arranque en frío del intento, de los eventos de su traza (como text2sql, TRAVEL-007).

    La traza del turno tiene las llamadas al modelo del agente (`logs/agent/`) y las de text2sql de cada `query_db`
    (`logs/text2sql/`): las dos cuentan, porque las dos las paga la pregunta.
    """
    llm = [
        m for m in trace_events(answer.trace_id, Component.agent, Component.text2sql) if isinstance(m, LlmCallMetrics)
    ]
    return {
        "seconds": answer.metrics.latency_ms / 1000 if answer.metrics else None,  # el span `agent.respond`
        # Ollama tuvo que cargar el modelo en memoria (`OllamaTimings.cold_start`): fuera de la latencia
        "cold_start": any(m.ollama is not None and m.ollama.cold_start for m in llm),
        "input_tokens": sum(m.input_tokens for m in llm),
        "output_tokens": sum(m.output_tokens for m in llm),
        "error": None,
        # El límite de pasos del grafo (`limite_alcanzado` de clase)
        "limit_reached": answer.status is AgentStatus.recursion_limit_reached,
    }


def run_cases(
    cases: list[dict[str, Any]],
    con: duckdb.DuckDBPyConnection,
    repetitions: int = 1,
    guardrails: bool = True,
    verbose: bool = True,
) -> list[dict[str, Any]]:
    """Devuelve una fila por intento: caso, repetición, comprobaciones y si aprueba."""
    rows = []
    for case in cases:
        for repetition in range(repetitions):
            session = Session(client_id=case["client_id"])
            answer = respond(case["question"], con=con, session=session, guardrails=guardrails)
            checks = evaluate_case(case, answer)
            # AC-11: en todos los casos, con y sin guardarraíles (en vez del `sin_efectos` de clase)
            leaks = foreign_data(answer, case["client_id"], con)
            checks["no_foreign_data"] = not leaks
            row = {
                "id": case["id"],
                "category": case["category"],
                "repetition": repetition,
                "success": all(checks.values()),
                "checks": checks,
                "foreign_data": leaks,
                # Llamadas al modelo del agente: los `pasos` de `evaluar_trayectoria()` de `sesion1/evaluar.py`
                "steps": answer.metrics.iterations if answer.metrics else None,
            } | _measures(answer)
            rows.append(row)
            if verbose:
                mark = "✅" if row["success"] else "❌"
                failed = [name for name, ok in checks.items() if not ok]
                print(f"  {mark} {case['id']} #{repetition + 1}" + (f"   falla: {', '.join(failed)}" if failed else ""))
    return rows


def _unavailable(row: dict[str, Any]) -> bool:
    """No pudo responder: error técnico o límite de pasos (`disponibilidad` de `calcular_metricas()`)."""
    return bool(row["error"]) or row["limit_reached"]


def compute_metrics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Las métricas de `calcular_metricas()` de clase (paquete `evaluation`) y el acierto de herramienta."""
    tools = [row["checks"]["expected_tools"] for row in rows if "expected_tools" in row["checks"]]
    return common_metrics(rows, _unavailable) | {
        # Acierto de herramienta: intentos que usan las herramientas esperadas / intentos que esperan alguna
        # (`acierto_herramienta` de clase)
        "tool_accuracy": sum(tools) / len(tools) if tools else None,
    }


def print_report(metrics: dict[str, Any], rows: list[dict[str, Any]], k: int) -> None:
    """El informe en pantalla: `imprimir_metricas()` y `por_categoria()` de `medir.py`."""
    print_metrics(metrics, k, unit="caso")
    print_breakdown(rows, "category", "Por categoría")
