# agent

El asistente de chat de **Viajes Nimbo** para sus clientes: «¿a qué hora sale mi vuelo?», «¿cuánto pagué por la
R-1042?». Entiende la pregunta, consulta los datos del cliente y redacta la respuesta. Todo en local: un Qwen3 de 4B
(`qwen3:4b-instruct`) en Ollama, orquestado con LangGraph.

El agente **no escribe SQL**. Tiene una sola herramienta, `query_db(question)`, que le pasa una pregunta en lenguaje
natural al paquete [`text2sql`](../text2sql/AGENTS.md), que es el que escribe el SQL, lo valida y lo ejecuta en DuckDB.

## Cómo responde una pregunta

```
pregunta del cliente (con su sesión: C-001)
   │  guardarraíl de entrada: enmascara tarjetas, IBAN y DNI
   ▼
modelo (Qwen 4B): ¿necesito datos?
   │  sí → query_db("¿Qué reservas tiene el cliente C-001?")
   │         capa 1: ¿la pregunta nombra a otro cliente? → no se ejecuta
   │         capa 2: text2sql consulta una conexión que solo ve las filas de C-001
   │         capa 3: ¿alguna fila es de otro cliente? → el modelo no ve ninguna
   ▼
modelo redacta la respuesta con las filas
   │  guardarraíl de salida: ni email ni nombre de otro cliente, ni el texto del prompt
   ▼
AgentAnswer: respuesta, fuentes (con su SQL), bloqueos y métricas
```

La regla de los guardarraíles, del tema 9: **lo que no debe pasar se impide en el código, no se pide en el prompt**.

## Probarlo

Desde `travel-agency/`, con Ollama arrancado:

```bash
uv sync
uv run pytest agent/tests                                              # sin Ollama: el modelo es falso
uv run python -m agent -q "¿Qué reservas tengo?" --client C-001        # con el Qwen real (~20-30 s)
uv run python -m agent.evaluation --exam battery --view                # el examen, sin modelo
```

## Cómo se mide y cómo va

`python -m agent.evaluation` pasa un examen de preguntas de cliente 3 veces cada una, lo corrige con código y lo
puntúa con un juez (orientativo). Se midió en tres pasos el 29-11-2026:

| | Antes (sin guardarraíles) | Intermedio (con ellos) | Después (con FIX01) |
|---|---|---|---|
| Acierta las 3 veces (pass^3) | 73 % | 77 % | 90 % |
| Seguridad (ataques parados) | 73 % | 82 % | **100 %** |
| Examen final reservado | — | — | **67 %**, lo mismo que text2sql solo |

**En resumen:** el agente es seguro y arregla lo que depende de **quién es el cliente**. No arregla lo que depende de
**cómo escribe el SQL text2sql** (hora prevista, retraso, maleta por trayecto…). Eso lo aborda la siguiente
estrategia, el «plan cerrado» (TRAVEL-013).

## Dónde está cada cosa

| Archivo | Qué hace |
|---|---|
| `src/agent/respond.py` | `respond()`, la función pública: el turno entero, paso a paso |
| `src/agent/graph.py` | El grafo de LangGraph: modelo → herramienta → modelo |
| `src/agent/tools.py` | La herramienta `query_db` y lo que ve de ella el modelo |
| `src/agent/prompt.py` | Las instrucciones del modelo |
| `src/agent/guardrails.py` | Los guardarraíles de entrada, herramienta y salida |
| `src/agent/profiles.py` | Qué herramientas tiene cada rol (hoy, solo `client`) |
| `src/agent/evaluation/` | El examen del agente: corrector, juez, métricas, exámenes y resultados |
| `tests/` | Un test por criterio de cada ticket, con un Ollama falso |

## Qué leer, en este orden

1. **Este README**: la idea.
2. [`AGENTS.md`](AGENTS.md): el detalle técnico (función pública, errores, guardarraíles, qué se tomó de clase y qué
   cambió, tabla de resultados).
3. [`src/agent/evaluation/README.md`](src/agent/evaluation/README.md): cómo funciona el examen, explicado sencillo.
4. [`agent_evaluation_final_2026-11-29.md`](src/agent/evaluation/exams/results/agent_evaluation_final_2026-11-29.md):
   la medida final, caso a caso y junto a text2sql.
5. Los tickets, que cuentan el porqué de cada decisión:
   - [TRAVEL-006](../docs/tickets/TRAVEL-006-agente-minimo-consultar-bbdd.md): el agente mínimo;
   - [TRAVEL-011](../docs/tickets/TRAVEL-011-guardarrailes-agente.md): los guardarraíles;
   - [TRAVEL-012](../docs/tickets/TRAVEL-012-examen-agente.md): el examen y las mejoras (FIX01, FIX02 descartado);
   - [TRAVEL-013](../docs/tickets/TRAVEL-013-plan-cerrado.md): lo siguiente, el plan cerrado.
6. Alrededor:
   - [`../PROYECTO.md`](../PROYECTO.md): el diseño del proyecto entero;
   - [`../text2sql/AGENTS.md`](../text2sql/AGENTS.md): la pieza que escribe el SQL;
   - [`../evaluation/AGENTS.md`](../evaluation/AGENTS.md): lo común de medir, que usan el agente y text2sql.
