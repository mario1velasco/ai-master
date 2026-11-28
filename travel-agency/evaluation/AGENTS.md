# AGENTS.md — `evaluation/`

> Estado: **hecho en TRAVEL-012** (2026-11-28). Lo común de medir una pieza con un examen. Lo usan text2sql
> (TRAVEL-007) y el agente (TRAVEL-012); en la fase 8 lo usará también el RAG.

## Propósito

Cuando llegó la segunda evaluación, la del agente, lo que era igual en las dos salió de text2sql a este paquete, como
pedía `docs/guia-evaluacion-estrategias-agente.md` §8.1. **Cómo se mide** es igual en todas las piezas y vive aquí.
**Qué se corrige** cambia en cada una: cada paquete se queda con su corrector, su trayectoria, sus exámenes y su
comando (`text2sql/src/text2sql/evaluation/`, `agent/src/agent/evaluation/`).

Depende de `contracts` y `telemetry`. No importa ningún otro paquete del proyecto.

## Archivos clave

- `src/evaluation/metrics.py`:
  - `common_metrics(rows, unavailable)`: tasa de éxito, pass^k, pass@k, latencia p50/p95 sin arranques en frío,
    disponibilidad, tokens, coste por pregunta y por caso resuelto.
  - `NO_ANSWER`: las medidas de un intento sin respuesta.
  - `print_metrics(m, k, unit)` y `print_breakdown(rows, key, title)`: el informe.
  - `percentile`, `RATE` (tarifa de `PRICE_PER_MILLION_TOKENS`) y los formatos `pct`, `seconds`, `per_thousand`.
- `src/evaluation/text.py`: `normalize()` (minúsculas, sin tildes, coma decimal) y `extract_json()` (el primer objeto
  JSON de un texto).
- `src/evaluation/traces.py`: `trace_events(trace_id, *components)` (los eventos de hoy de una traza) y
  `llm_usage(events)` (tokens y arranque en frío de las llamadas al modelo).

## Cómo se usa

Cada fila es un intento. Lleva, al menos, `id`, `success`, `seconds`, `cold_start`, `input_tokens`,
`output_tokens`, `error` y `limit_reached`. Cada paquete le añade sus claves y sus métricas propias.

```python
from evaluation import NO_ANSWER, common_metrics, llm_usage, print_breakdown, print_metrics, trace_events

row = {"seconds": 12.3, **llm_usage(trace_events(trace_id, Component.agent, Component.text2sql)), "error": None, ...}
row = NO_ANSWER | {"error": exc.code, ...}               # Ollama falló: suspende y cuenta como no disponible
metrics = common_metrics(rows, unavailable=lambda row: bool(row["error"]) or row["limit_reached"]) | {...propias}
print_metrics(metrics, k=3, unit="caso")                 # «pregunta» en text2sql
print_breakdown(rows, "category", "Por categoría")
```

**En qué se fija de clase**:
- `calcular_metricas()`, `imprimir_metricas()`, `percentil()` y `por_categoria()` de
  `09_evaluacion_fiabilidad_seguridad/codigo_ejercicios/sesion1/medir.py`.
- `normalizar()` de `comun/evaluacion.py` y `extraer_json()` de `comun/utilidades.py`, línea a línea.
- El coste por caso resuelto de `01_medir_metricas_pruebas_benchmarks/Soluciones_sesion1/deber_base.py`.

**Desvíos** (de TRAVEL-007, que se mantienen):
- Los tokens y la latencia salen de los eventos de la traza, no del resultado.
- Un intento con arranque en frío no entra en la latencia.
- Un error técnico no entra en la latencia ni en los tokens.

## Ejecutar y testear

No tiene tests propios. Lo cubren los de los dos paquetes que lo usan: `uv run pytest text2sql/tests agent/tests`.

## Decisiones y trampas

- **No hay ningún `if` por pieza.** Lo que es de una sola pieza lo imprime ella después de `print_metrics`: la
  trayectoria en text2sql, el acierto de herramienta en el agente.
- **`normalize()` es la de clase, sin más.** El agente le añade antes un paso propio: quitar los puntos de miles
  (AC-7 de TRAVEL-012), que text2sql no necesita.
- **`trace_events` lee el archivo de hoy entero en cada intento.** Son unos 30 ms con 750 eventos. Si los logs del
  día crecen mucho, conviene leerlos una sola vez por medida.
