# AGENTS.md — `contracts/`

> Estado: **fase 1c + `SqlResult` (fase 5) + `AgentAnswer` y `ComponentError` (fase 6) + `ConversionMetrics` (fase 4)
> + `RagHit` y `RagResult` (fase 8)**.
> Hechas las métricas `BaseMetrics`, `LlmCallMetrics`, `SqlMetrics`, `RagMetrics`, `AgentMetrics`, `ApiMetrics` y
> `ConversionMetrics`, el resultado de text2sql
> `SqlResult`, el del agente `AgentAnswer`, el de la búsqueda `RagResult` y el error con código `ComponentError`. Lo
> que falta se crea en la fase de
> su paquete: ver **Pendiente** al final.

## Propósito

Esquemas Pydantic compartidos por todos los paquetes. Cada resultado de cada paquete lleva sus métricas
(sección 8 de [`../PROYECTO.md`](../PROYECTO.md)). No depende de ningún otro paquete del proyecto: solo de `pydantic`.

## Archivos clave

```
src/contracts/sql.py    # SqlResult, SqlQuery, SqlStatus: lo que devuelve text2sql.ask() (TRAVEL-005)
src/contracts/agent.py  # AgentAnswer, Source, AgentStatus, SourceType: lo que devuelve agent.respond() (TRAVEL-006);
                        # Session, Block, BlockType: la sesión y los bloqueos de los guardarraíles (TRAVEL-011)
src/contracts/rag.py    # RagResult, RagHit, Mode, Reranker: lo que devuelve rag.search() (TRAVEL-019)
src/contracts/errors.py # ComponentError: el error con código que lanzan text2sql, el agente y rag (TRAVEL-006)
src/contracts/metrics/
├── __init__.py      # reexporta todo lo público
├── enums.py         # Status, Component, EscalationReason (safety / step_limit, TRAVEL-014)
├── base.py          # BaseMetrics, Versions, METRICS_SCHEMA_VERSION, short_hash, check_or_fill
├── sql.py           # SqlMetrics (span sql.run, uno por cada SQL)
├── rag.py           # RagMetrics, ScoreStats (span rag.search)
├── agent.py         # AgentMetrics (span agent.respond; solo totales)
├── api.py           # ApiMetrics (span raíz de cada petición)
├── conversion.py    # ConversionMetrics, ConversionMethod (span conversion.document, uno por documento; TRAVEL-015)
└── llm/
    ├── enums.py     # LlmProvider, LlmPurpose, FinishReason
    ├── ollama.py    # OllamaTimings (tiempos en ns de la API nativa de Ollama + derivados)
    ├── cost.py      # CostRate, CostEstimate (misma fórmula que estimate_cost de triage)
    └── call.py      # LlmCallMetrics(BaseMetrics)
```

## API pública

```python
from contracts.metrics import (
    BaseMetrics,
    LlmCallMetrics,
    SqlMetrics,
    RagMetrics,
    ScoreStats,
    AgentMetrics,
    ApiMetrics,
    ConversionMetrics,
    ConversionMethod,
    OllamaTimings,
    CostRate,
    CostEstimate,
    Versions,
    Status,
    Component,
    EscalationReason,
    LlmProvider,
    LlmPurpose,
    FinishReason,
    METRICS_SCHEMA_VERSION,
    short_hash,
)
```

- `OllamaTimings.from_ollama_response(data)`: lee los tiempos del JSON de `/api/chat` e ignora el resto.
- `CostEstimate.from_tokens(input_tokens, output_tokens, rate)`: coste equivalente frente a una tarifa de referencia.
- `short_hash(text)`: sha256 de 16 caracteres para `input_hash`.
- `ScoreStats.from_scores(scores)`: máximo, mínimo y media de los scores; `None` si no hay pasajes.
- `from contracts.sql import SqlResult, SqlQuery, SqlStatus`: `status` (`ok` / `no_sql` / `sql_error`), `queries`
  (SQL, columnas, filas, `truncated` y su `metrics: SqlMetrics`), `model_text`, `error`, `llm_calls` y `trace_id`
  (TRAVEL-007: con él se encuentran los eventos de esa pregunta en `logs/text2sql/`, como el `traza_id` del tema 9).
  Las métricas van **en cada consulta**, no en el resultado: una respuesta puede traer varios SQL.
- `from contracts.agent import AgentAnswer, Source, AgentStatus, SourceType`: `answer`, `status` (`ok` /
  `recursion_limit_reached`), `answered_without_data`, `sources` (una por consulta `ok`: tipo, vistas, filas y `sql`),
  `tools_used`, `observations` (lo que recibió el modelo de cada herramienta ejecutada, tal cual, como
  `Resultado.observaciones` del tema 9: la evidencia del juez y de la comprobación de fugas, TRAVEL-012),
  `tool_arguments` (lo que pidió el modelo a cada una, en el mismo orden: los `argumentos` de `Paso`, TRAVEL-012),
  `blocks`, `versions`, `trace_id` y `metrics: AgentMetrics` (null si la telemetría no pudo registrarlas).
- `from contracts.agent import Session, Block, BlockType` (TRAVEL-011): `Session(client_id, role="client")` es quién
  habla con el agente (el `contexto` de clase; inmutable; `role` es texto libre para que un rol sin chat llegue al
  agente y lo rechace con `unknown_role`). `Block(type, reason)` es algo que bloquearon o modificaron los
  guardarraíles, con `BlockType` `input` / `tool` / `output`; va en `AgentAnswer.blocks` y es también el artifact de una
  llamada a herramienta bloqueada.
- `AgentMetrics.input_blocks`, `tool_blocks` y `output_blocks` (TRAVEL-011): los recuentos de bloqueos del turno por
  punto de control, a 0 por defecto (el detalle va en `AgentAnswer.blocks`).
- `from contracts.errors import ComponentError`: `ComponentError(code, component, message)` y `as_dict()`. Vivía en
  `text2sql`; pasó aquí en TRAVEL-006 porque lo lanzan varios paquetes y la API lo convertirá en su respuesta de
  error. `component` es texto libre (`"ollama"`, `"agent"`…), no el enum `Component` de las métricas.
- `AgentMetrics.answered_without_data` (antes `abstained`, renombrado en TRAVEL-006): lo pone el código, `true` si
  ninguna consulta a la base salió bien.

## Ejecutar y testear

Desde la raíz `travel-agency/`:

```bash
uv sync
uv run pytest contracts/tests
```

Sin variables de entorno.

## Convenciones (patrón de la clase 4, `04_api_sdks_ia/Clases/02` y `06`)

- Todos los modelos con `ConfigDict(extra="forbid")`. Cada campo lleva `Field(description=...)` y sus restricciones
  (`ge=0`, `le=2`…); un test comprueba que ningún campo se queda sin descripción.
- Valores cerrados con `StrEnum`, la versión moderna de `class X(str, Enum)` de la clase 4.
- **Nombres de campo en inglés** (`latency_ms`, `input_tokens`); **descripciones y docstrings en español**.
- **Campos derivados** (`total_tokens`, `tokens_per_second`, `truncated`, `context_usage_pct`, los ms de Ollama…)
  son campos normales `= None` que rellena un `model_validator(mode="after")` con `check_or_fill`. **No uses
  `@computed_field`**: con `extra="forbid"` sale en `model_dump` pero hace fallar el `model_validate` de ese mismo
  volcado, y los JSONL se tienen que poder releer. Si el derivado ya viene relleno, se comprueba que cuadra.
- Fechas siempre con zona horaria. `status=error` obliga a `error_type`; `status=ok` lo prohíbe.
- Algo nuevo que medir sin cambiar el esquema → `attributes`. Si se cambia el esquema de forma incompatible,
  sube `METRICS_SCHEMA_VERSION`.

## Decisiones y trampas

- La `description` de un campo cuyo tipo es un enum **no puede ser igual al docstring del enum**: si lo es,
  Pydantic la quita del JSON Schema.
- Los tests construyen los modelos con `Model.model_validate(dict)`, no con `Model(**dict)`: así ty no se queja y
  es como llegan los datos al releer un JSONL.
- Los tiempos de `OllamaTimings` solo los da la API **nativa** de Ollama (`/api/chat`), no la compatible con
  OpenAI (`/v1`).
- **Clase de métricas nueva → regístrala en `METRICS_TYPES` de `telemetry/src/telemetry/event.py`.** Si no, se
  escribe pero no se puede releer. Un test de telemetry falla si se te olvida.
- Las métricas de un paso padre llevan **solo totales**: el detalle de cada paso hijo está en su propio span
  (`parent_span_id`). Por eso `AgentMetrics` no tiene lista de pasos y `ApiMetrics` no repite `latency_ms`
  (duración total) ni un `request_id` (es el `trace_id`).
- `SqlMetrics` sin `generation_ms`, `validation_ms` ni `execution_ms` (quitados en TRAVEL-005): el validador
  valida y ejecuta a la vez y el LLM tiene su propio span, así que la duración es la `latency_ms` de cada span.
- `structured_output` es solo para esquemas JSON (`format`): ofrecer tools no cuenta (`tools_offered`/`tool_calls`).
- `ApiMetrics.http_method` usa `http.HTTPMethod` de la librería estándar, no un enum propio.
- Reglas entre campos: SQL rechazado ⇒ `rejection_reason` y nunca `rows_returned`;
  RAG con pasajes ⇔ `scores`; `tools_used` sin repetidos y `tool_call_count` ≥ su longitud.
- `ruff format` también formatea los bloques de código de los `.md`: pásalo solo a `src/` y `tests/`.

## Pendiente (no olvidar)

Se decidió el 2026-10-31 no diseñarlos antes de tiempo: dependen de decisiones de su fase. Cada uno se crea
**en la fase indicada**, con su campo de métricas, y se tacha de aquí (y de la sección "Contratos pendientes"
del `AGENTS.md` raíz).

| Qué | Fase | Depende de |
|---|---|---|
| ~~`ConversionMetrics`~~ hecho en TRAVEL-015 (`metrics/conversion.py`: `file`, `format`, `method`, `pages`, `ms_per_page` derivado, `tables`, `empty_pages`, `missing_words`, `added_words`, `warnings`; un fallo va como `status` rejected/error con el motivo en `error_type`) | 4 | — |
| ~~`SqlResult`~~ hecho en TRAVEL-005 (`contracts/sql.py`; `metrics` en cada `SqlQuery`) | 5 | — |
| ~~`AgentAnswer`~~ hecho en TRAVEL-006 (`contracts/agent.py`; `metrics: AgentMetrics`) | 6 | — |
| `SystemMetrics` (CPU, RAM, VRAM, GPU, modelos cargados), opcional | 7 | Si compensa medirlo por petición |
| ~~`RagHit` / `RagResult`~~ hecho en TRAVEL-019 (`contracts/rag.py`: el pasaje con su ficha, sus puestos, `trusted` y `audience`; `metrics: RagMetrics` y `trace_id` en `RagResult`) | 8 | — |
