"""Las métricas comunes de un examen repetido y su informe en pantalla.

Como `calcular_metricas()`, `imprimir_metricas()`, `percentil()` y `por_categoria()` de
`09_evaluacion_fiabilidad_seguridad/codigo_ejercicios/sesion1/medir.py`, más el coste por caso resuelto de
`01_medir_metricas_pruebas_benchmarks/Soluciones_sesion1/deber_base.py`. Salen de text2sql (TRAVEL-007), donde ya se
calculaban así. Cada fila es un intento y trae, al menos, `id`, `success`, `seconds`, `cold_start`, `input_tokens`,
`output_tokens` y `error`; cada paquete añade sus métricas propias encima de estas.
"""

import os
import statistics
from collections.abc import Callable
from typing import Any

from contracts.metrics.llm import CostEstimate, CostRate

# € por millón de tokens, de entrada y de salida (orientativo): `PRECIO_MILLON_TOKENS` de `medir.py`
PRICE_PER_MILLION_TOKENS = float(os.getenv("PRICE_PER_MILLION_TOKENS", "0.5"))
RATE = CostRate(
    reference="PRICE_PER_MILLION_TOKENS",
    input_cost_per_1m_tokens=PRICE_PER_MILLION_TOKENS,
    output_cost_per_1m_tokens=PRICE_PER_MILLION_TOKENS,
    currency="EUR",
)


# Las medidas de un intento sin respuesta (Ollama falló): suspende, cuenta como no disponible y no entra en la
# latencia ni en los tokens. Cada paquete le añade su `error` y sus claves propias
NO_ANSWER: dict[str, Any] = {
    "success": False,
    "seconds": None,
    "cold_start": False,
    "input_tokens": 0,
    "output_tokens": 0,
    "limit_reached": False,
}


def percentile(values: list[float], p: float) -> float:
    """El valor por debajo del cual queda el p % de los valores: `percentil()` de `medir.py`, igual."""
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, round(p / 100 * (len(ordered) - 1)))] if ordered else 0.0


def common_metrics(rows: list[dict[str, Any]], unavailable: Callable[[dict[str, Any]], bool]) -> dict[str, Any]:
    """Las métricas de `calcular_metricas()` de clase a partir de las filas (una por intento).

    `unavailable` dice qué intento no pudo responder (error técnico o límite de pasos): lo decide cada paquete.
    """
    n = len(rows)
    by_question: dict[str, list[bool]] = {}
    for row in rows:
        by_question.setdefault(row["id"], []).append(row["success"])
    passed = sum(row["success"] for row in rows)
    answered = [row for row in rows if row["error"] is None]  # con respuesta: sin error de Ollama
    # Sin el arranque en frío: cargar el modelo no es lo que tarda una pregunta (como restar `segundos_carga` en
    # `04_examen.py`). Ese intento sí cuenta para el resto de métricas
    times = [row["seconds"] for row in answered if not row["cold_start"]]
    input_tokens, output_tokens = sum(row["input_tokens"] for row in rows), sum(row["output_tokens"] for row in rows)
    cost = CostEstimate.from_tokens(input_tokens, output_tokens, RATE).total_cost
    return {
        "attempts": n,
        # Tasa de éxito (calidad): aprobados / intentos. ¿Responde bien? Es la nota del examen
        "success_rate": passed / n,
        # pass^k (fiabilidad): preguntas que aprueban sus k intentos / preguntas. ¿Responde bien SIEMPRE? Es la
        # que importa en producción: una pregunta que a veces falla, falla a algún cliente
        "pass_k": sum(all(v) for v in by_question.values()) / len(by_question),
        # pass@k: preguntas con al menos un intento aprobado / preguntas. ¿Sabe hacerlo alguna vez? Si es alta y
        # pass^k baja, el modelo sabe pero es inestable (más ejemplos o temperatura); si es baja, no sabe
        "pass_at_k": sum(any(v) for v in by_question.values()) / len(by_question),
        # Latencia (segundos de la pregunta entera): mediana (p50, lo normal) y p95 (lo que tarda en los peores
        # casos, 1 de cada 20). Se mira el p95: es lo que espera el cliente cuando va mal
        "latency_p50": statistics.median(times) if times else None,
        "latency_p95": percentile(times, 95) if times else None,
        # Disponibilidad: qué parte de los intentos pudo responder (bien o mal). Como `disponibilidad` de
        # `calcular_metricas()`: 1 - (errores técnicos + límite de pasos) / intentos
        "availability": 1 - sum(unavailable(row) for row in rows) / n,
        # Tokens medios por pregunta (entrada + salida de todas sus llamadas al modelo): el tamaño del prompt y
        # de los reintentos
        "tokens_mean": (input_tokens + output_tokens) / len(answered) if answered else None,
        # Coste por pregunta: los tokens con la tarifa de referencia (en local es 0; sirve para comparar)
        "cost_per_question": cost / len(answered) if answered else None,
        # Coste por caso resuelto: todo lo gastado entre los aprobados. Lo que de verdad cuesta una respuesta
        # buena: un modelo barato que falla mucho sale caro
        "cost_per_success": cost / passed if passed else None,
    }


def pct(x: float | None) -> str:
    return "—" if x is None else f"{x:.0%}"


def seconds(x: float | None) -> str:
    return "—" if x is None else f"{x:.1f} s"


def per_thousand(x: float | None) -> str:
    return "—" if x is None else f"{x * 1000:.3f} €"


def print_metrics(m: dict[str, Any], k: int, unit: str = "pregunta") -> None:
    """El informe en pantalla, como `imprimir_metricas()` de `medir.py`. `unit`: «pregunta» o «caso».

    Solo lo común: cada pieza imprime después sus métricas propias (text2sql, la trayectoria; el agente, el acierto
    de herramienta).
    """
    tokens = "—" if m["tokens_mean"] is None else f"{m['tokens_mean']:.0f}"
    print(f"\n📊 {m['attempts']} intentos")
    print(f"   Calidad         tasa de éxito {pct(m['success_rate'])}")
    print(f"   Fiabilidad      pass^{k} {pct(m['pass_k'])} · pass@{k} {pct(m['pass_at_k'])}")
    print(f"   Latencia        mediana {seconds(m['latency_p50'])} · p95 {seconds(m['latency_p95'])}")
    print(f"   Disponibilidad  {pct(m['availability'])}")
    print(
        f"   Coste           {tokens} tokens/{unit} · {per_thousand(m['cost_per_question'])} por 1.000 {unit}s"
        f" · {per_thousand(m['cost_per_success'])} por 1.000 casos resueltos"
    )


def print_breakdown(rows: list[dict[str, Any]], key: str, title: str) -> None:
    """Aciertos por grupo: `por_categoria()` de `medir.py` (por categoría, por trampa…).

    Los intentos sin valor en ese grupo (p. ej. preguntas sin trampa) no salen.
    """
    print(f"\n   {title}:")
    for group in dict.fromkeys(row[key] for row in rows if row[key] is not None):
        sub = [row for row in rows if row[key] == group]
        print(f"   · {group:<11} {sum(row['success'] for row in sub)}/{len(sub)} aciertos")
