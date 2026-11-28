"""Lo común de medir una pieza con un examen (TRAVEL-012): métricas, informe, comparar textos y leer las trazas.

Sale de la evaluación de text2sql (TRAVEL-007) al llegar la segunda, la del agente, como decía
`docs/guia-evaluacion-estrategias-agente.md` §8.1. Sigue `09_evaluacion_fiabilidad_seguridad/codigo_ejercicios/
sesion1/medir.py` y `comun/evaluacion.py`. Cada paquete conserva su corrector, su trayectoria y sus exámenes.
"""

from evaluation.metrics import NO_ANSWER, common_metrics, pct, print_breakdown, print_metrics, seconds
from evaluation.text import extract_json, normalize
from evaluation.traces import llm_usage, trace_events

__all__ = [
    "NO_ANSWER",
    "common_metrics",
    "extract_json",
    "llm_usage",
    "normalize",
    "pct",
    "print_breakdown",
    "print_metrics",
    "seconds",
    "trace_events",
]
