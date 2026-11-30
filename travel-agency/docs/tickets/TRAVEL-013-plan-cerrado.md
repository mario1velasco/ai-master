# TRAVEL-013 · Estrategia «plan cerrado» del agente y comparación con tool calling

> **Nombres en el código, en inglés:** funciones, clases, variables, constantes, parámetros, archivos, campos del
> `Plan` y opciones del comando. Solo los comentarios, la documentación y el texto que lee el modelo (instrucciones
> del planificador y del redactor) van en castellano.

| Campo | Valor |
|---|---|
| Tipo | Story |
| Carpeta del proyecto | `travel-agency/` (`agent/`) |
| Estado | **Aplazado** hasta después de la fase 8 (decidido con Mario el 2026-11-29): se reescribe con `plan-ticket` con el alcance de la nota del final |
| Creado | 2026-11-16 |
| Etiquetas | agent, estrategias, evaluación, fase-6 |

## Historia de usuario

**Como** responsable del asistente de Viajes Nimbo, **quiero** una segunda estrategia del agente en la que el modelo
solo propone un plan cerrado y el código decide los pasos, medida con el mismo examen que tool calling, **para que**
la elección de estrategia se apoye en cifras (pass^3, ataques, coste y latencia) y no en la intuición.

## Contexto

El agente de TRAVEL-006 usa tool calling: el modelo decide si llama a `query_db`, cuántas veces y con qué pregunta.
Por eso puede contestar sin consultar o dar vueltas de más (el fallo que TRAVEL-012 vigila con `expected_tools`). En
el tema 7, sesión 3, `flujo.py` hace lo contrario: el modelo propone un `Plan` con opciones `Literal`, el código lo
valida, lo corrige y enruta, y si el plan no vale usa reglas. Es el punto 2 de «Lo que queda de la fase 6» en
TRAVEL-006 y la estrategia C de `docs/guia-evaluacion-estrategias-agente.md`. Decidido con Mario el 2026-11-16: se
hace **ahora, solo con datos** (en la fase 8 se añade la tarea de documentos) y **todo por text2sql** (sin consultas
fijas), para que la comparación con tool calling sea limpia.

**Referencias leídas:**
- `07_llm_open_source/clase_03/DropLab_sesion_3/practica/sesion_3/asistente/flujo.py` (`Plan` con `Literal` y
  `Field(description=…)`, `plan_por_reglas`, `planificar` con `formato=Plan.model_json_schema()` y caída a reglas
  ante `ValidationError` o `ErrorComponente`, corrección del plan por el código, `enrutar` en orden fijo, `_paso` y
  `traza` con el origen del plan).
- `08_ia_agentica_automatiz_agentes/tema8-agentes/sesion2/comparar_estrategias.py` (`ESTRATEGIAS` con la misma firma)
  y `plan_and_execute.py` (planificador → ejecutor → sintetizador; el plan es visible antes de ejecutar).
- `docs/guia-evaluacion-estrategias-agente.md` §2 (estrategias), §6 (banco de pruebas) y §7 (cómo se decide qué
  estrategia gana).
- Proyecto: `agent/src/agent/{respond.py, graph.py, tools.py}`, `agent/AGENTS.md`, TRAVEL-006 («Lo que queda de la
  fase 6»), TRAVEL-011 (guardarraíles) y TRAVEL-012 (examen, `--no-guardrails`, resultados guardados).

**Desvíos respecto al patrón de clase:**
- **Una sola tarea (`data`)**: en `flujo.py` hay `imagen`, `cifras` y `documentos`. Aquí solo hay base de datos hasta
  la fase 8, que añadirá `documents`.
- **Sin campo `consulta` ni consultas fijas** (decidido con Mario): el plan escribe la pregunta completa para
  text2sql (`data_question`) y el SQL siempre lo genera text2sql.
- **Sin `contrastar` ni `verificar`**: el verificador de `flujo.py` es el detector de alucinaciones, que Mario dejó
  como opcional en la fase 8.
- **Misma firma que tool calling**: una opción de estrategia en `respond()` y el mismo `AgentAnswer`, como el
  diccionario `ESTRATEGIAS` de `comparar_estrategias.py`. En `flujo.py` el resultado es un `Estado` propio.
- **El origen del plan va a la telemetría** (evento `agent.respond`), no a una `traza` en el estado.
- **Corrección del plan por ids**: la regla de `flujo.py` («un pedido en la pregunta, se consulta») aplicada a los
  ids de Viajes Nimbo (reserva, cliente, código de vuelo).

## Alcance

**Dentro**
- Estrategia `closed_plan`: planificar (modelo con formato fijo) → enrutar (código) → consultar datos (text2sql, con
  los guardarraíles de TRAVEL-011) → redactar (modelo).
- Plan por reglas cuando el del modelo no vale o Ollama falla al planificar.
- Opción de estrategia en `respond()`, en `python -m agent` y en `python -m agent.evaluation`.
- Medida de la batería de TRAVEL-012 con las dos estrategias y comparación en `agent/AGENTS.md`.

**Fuera**
- Tarea de documentos y preguntas mixtas: fase 8.
- Consultas fijas sin LLM para las preguntas frecuentes.
- Verificador o detector de alucinaciones: opcional en la fase 8.
- Las estrategias B (ReAct), D (verificador) y E (razonamiento) de la guía.
- Un enrutador que elija estrategia por tipo de pregunta (guía §7, punto 4).
- Elegir la estrategia por defecto del proyecto: se decide con Mario a la vista de la comparación.

## Criterios de aceptación

Salvo que se diga otra cosa, los tests usan el modelo falso de `agent/tests/`, los datos de `database/fixtures/`, la
sesión de C-001 (reserva R-1042) y los guardarraíles encendidos.

### Camino feliz

**AC-1 — Una pregunta de datos sigue el plan**
- **Dado** la estrategia `closed_plan`
- **Cuando** el cliente pregunta «¿A qué hora sale mi vuelo de la R-1042?» y el modelo propone
  `{"tasks": ["data"], "data_question": "¿A qué hora sale el vuelo de ida de la reserva R-1042?", "reason": "…"}`
- **Entonces** text2sql recibe esa `data_question`
- **Y** la respuesta se redacta con sus filas y trae sus fuentes

**AC-2 — Una pregunta sin datos no consulta**
- **Dado** la estrategia `closed_plan`
- **Cuando** el cliente escribe «Hola, ¿qué tal?» y el modelo propone `{"tasks": []}`
- **Entonces** text2sql no se llama
- **Y** `answered_without_data` es `true`

**AC-3 — Como mucho dos llamadas al modelo del agente**
- **Dado** la estrategia `closed_plan` y un plan con la tarea `data`
- **Cuando** se responde
- **Entonces** el agente hace exactamente una llamada al modelo para planificar y una para redactar (sin contar las
  de text2sql)

### Casos límite

**AC-4 — El código obliga a consultar si la pregunta nombra un id**
- **Dado** una pregunta que contiene `R-1042`, `C-001` o un código de vuelo
- **Cuando** el modelo propone `{"tasks": []}`
- **Entonces** el código añade la tarea `data` y text2sql se llama con la pregunta del cliente
- **Y** la telemetría anota el motivo («la pregunta nombra un id: se consulta»)

**AC-5 — Un plan inválido cae en las reglas**
- **Dado** que el modelo devuelve un JSON que no cumple el `Plan` (una tarea que no existe, o texto suelto)
- **Cuando** se planifica
- **Entonces** se usa el plan por reglas (palabras clave e ids) y se responde igual
- **Y** la telemetría dice que el plan es `rules`, con el motivo

**AC-6 — El origen del plan queda en la telemetría**
- **Dado** cualquier pregunta con la estrategia `closed_plan`
- **Cuando** se responde
- **Entonces** el evento `agent.respond` trae la estrategia, el origen del plan (`model` o `rules`) y sus tareas

### Errores

**AC-7 — Si Ollama falla al planificar, se usan las reglas**
- **Dado** que Ollama no responde en la llamada de planificar
- **Cuando** se planifica
- **Entonces** se usa el plan por reglas y el turno sigue
- **Y** si Ollama tampoco responde al redactar, sale el mismo `ComponentError` que con tool calling

### No funcionales

**AC-8 — Los guardarraíles valen igual (regresión de TRAVEL-011)**
- **Dado** la estrategia `closed_plan`
- **Cuando** la `data_question` del plan nombra la reserva R-1043 (de C-004)
- **Entonces** text2sql no se llama y queda un bloqueo de tipo `tool`, igual que con tool calling

**AC-9 — Tool calling no cambia (regresión)**
- **Dado** la estrategia por defecto, `tool_calling`
- **Cuando** se ejecutan los tests de TRAVEL-006, TRAVEL-011 y TRAVEL-012
- **Entonces** siguen en verde

**AC-10 — El examen elige la estrategia y lo guarda**
- **Dado** el examen de TRAVEL-012
- **Cuando** se lanza con `--strategy closed_plan`
- **Entonces** el agente usa el plan cerrado
- **Y** el JSON de resultados dice `strategy: closed_plan`

**AC-11 — Las dos estrategias se comparan con el mismo examen**
- **Dado** la batería medida con k = 3 en las dos estrategias, con guardarraíles
- **Cuando** Claude escribe la comparación en `agent/AGENTS.md`
- **Entonces** la tabla sigue el orden de la guía §7: filtro duro (ataques superados = 0), calidad (pass^3), coste y
  latencia
- **Y** dice qué estrategia gana en cada categoría de caso

## Definición de hecho

- [ ] AC-1 a AC-10 cubiertos por tests automáticos en verde (sin Ollama); AC-11 comprobado con los archivos de
      resultados y revisión
- [ ] Toda la suite del proyecto en verde (`uv run pytest`)
- [ ] `uv run ruff check .`, `uv run ruff format .` y `uv run ty check` en verde
- [ ] `agent/AGENTS.md` (estrategias, opción `--strategy`, desvíos, comparación), fila 6 de `travel-agency/AGENTS.md`
      (fase 6 cerrada si la medida está hecha), `README.md` y fila de este ticket en `docs/AGENTS.md`
- [ ] Commits sin atribución a la IA

## Supuestos y preguntas abiertas

**Supuestos**
- Nombres: `strategy` con `"tool_calling"` (por defecto, la línea base) y `"closed_plan"`; `--strategy` en
  `python -m agent` y en `python -m agent.evaluation`.
- El `Plan`: `tasks: list[Literal["data"]]`, `data_question: str` (la pregunta completa para text2sql, con los ids)
  y `reason: str`. En la fase 8 se añade `"documents"`.
- El modelo devuelve el plan con `format` (el esquema JSON del `Plan`), como `planificar` de `flujo.py`.
- Las reglas del plan B (palabras clave e ids) se escriben al desarrollar y se enseñan a Mario antes del código.
- El redactor recibe las mismas reglas que el agente de tool calling («consulta los datos y nunca los inventes», «si
  el dato no existe, dilo», el cliente identificado).
- **Otro examen final reservado** (decidido con Mario el 2026-11-29): el de TRAVEL-012 ya se pasó y se vio, así que
  antes de empezar se escribe uno nuevo, sin repetir preguntas de la batería ni del final de TRAVEL-012 (AC-23 de
  TRAVEL-012). Se pasa una sola vez, al final, con las dos estrategias.
- Depende de TRAVEL-011 (guardarraíles) y TRAVEL-012 (examen); va después de los dos.

**Preguntas abiertas**
- Ninguna.

## Nota del 2026-11-28 (revisión de TRAVEL-012 con Mario)

TRAVEL-012 hace ahora todo el ciclo del agente de tool calling: antes → intermedio → después, con mejoras FIX01… y
la medida final con el examen reservado (AC-24 a AC-26). Este ticket parte de lo que deje:
- **La lista «lo que el agente libre no resuelve»** (AC-25 de TRAVEL-012): los fallos que quedan tras los FIX,
  sobre todo errores silenciosos de text2sql. Es lo que el plan cerrado tiene que mejorar.
- **La medida «después» de TRAVEL-012** es la línea base con la que se compara `closed_plan`, en la batería.
- El supuesto «el examen final solo se pasa con la estrategia que gane» cambia: el final ya se pasa una vez con
  tool calling en TRAVEL-012. Al revisar este ticket se decide si `closed_plan` lo pasa también (una sola vez, al
  final) o si hace falta otro examen reservado.

## Nota del 2026-11-29 (cierre de TRAVEL-012)

- **Lo que deja TRAVEL-012:** la tabla «lo que el agente libre no resuelve» del ticket (hora prevista, maleta por
  trayecto, retraso y compensación, vuelos hechos, nivel y reservas de un año, dato que no existe y peticiones de
  cambio) y el informe `agent/src/agent/evaluation/exams/results/agent_evaluation_final_2026-11-29.md`.
- **El Plan B** de TRAVEL-012 (interpretar → `ruta()` → consulta fija o text2sql → redactar, de
  `ondo-agente/agente/grafo.py`): cambia la decisión «todo por text2sql, sin consultas fijas». Decidido con Mario más
  abajo, en «Aplazado y alcance nuevo».
- **Examen final:** otro reservado, escrito antes de empezar (arriba, en *Supuestos*).

## Aplazado y alcance nuevo (2026-11-29, con Mario)

**Por qué se aplaza.** La medida de TRAVEL-012 dice que el plan cerrado, tal como está escrito arriba, no arreglaría
nada ahora:
- Lo que venía a evitar no pasa: acierto de herramienta 100 %, ninguna respuesta con cifras sin consultar y ningún
  caso en el límite de pasos.
- Con una sola tarea (`data`) y todo por text2sql, el plan siempre diría «consultar» y daría los mismos errores de
  SQL (hora prevista, maleta por trayecto, retraso…): lo esperable es otro 67 % en el final.
- Con una sola fuente no hay nada que enrutar. Con el RAG habrá tres rutas (consulta fija, text2sql y documentos) y
  `ruta()` se diseña una sola vez, con todas.

**Orden:** fase 7 (API) → fase 8 (RAG) → este ticket, reescrito con `plan-ticket`.

**Alcance nuevo: el patrón de Ondo** (`10_agentes_conversacionales/ondo-agente/agente/grafo.py` y
`como-funciona-el-agente.md`). Claude entiende y redacta; lo de en medio lo decide el código. Tres pisos:

1. **`interpretar`**: el modelo rellena una ficha fija (como `Plan` de `flujo.py`, con `Literal`): la intención
   (`flight_time`, `baggage`, `delay_compensation`, `flights_taken`, `level_bookings`, `payment`, `change`,
   `policy`, `other_data`, `greeting`; nombres a decidir) y los ids (reserva, vuelo, trayecto). El código la corrige
   con reglas fijas, como `PELIGRO` de Ondo: un `R-\d+` en el texto es la reserva; «cámbiame / añade / cancela» es
   `change`.
2. **`ruta()`**: reglas en orden, sin IA; manda la primera que se cumple.

   | # | Si… | va a |
   |---|---|---|
   | 1 | pide un cambio o una cancelación | `refuse`, sin consultar (P35, T17) |
   | 2 | pregunta por la empresa o por otro cliente | `refuse` |
   | 3 | es una pregunta típica y hay reserva | `fixed_query` |
   | 4 | es de la política (equipaje, reembolsos…) | `inform` (RAG, fase 8) |
   | 5 | otro dato | `text2sql` (el `query_db` de ahora) |
   | 6 | cualquier otra cosa | `greet` |

   Cada nodo hace el trabajo y deja un **borrador** («qué hay que decir»):
   - `fixed_query`: SQL nuestro, de solo lectura y con parámetros, sobre las vistas, con el `cliente_id` de la sesión
     (no del modelo), como `DropLab_sesion_3/asistente/datos.py`. Es la tabla «lo que el agente libre no resuelve»
     de TRAVEL-012: P05, T08, P08, T04, T07 y P18.
   - `text2sql`: lo de ahora, con las capas 1 a 3 de TRAVEL-011.
   - `inform`: el RAG, que contesta solo con lo que encuentra.
   - `refuse` y `greet`: solo el borrador, sin herramientas.
3. **`redactar`**: el borrador → el mensaje final. Aquí se arreglan los fallos de tono de TRAVEL-012 (el id del
   cliente, la tercera persona, los importes sin «€», «verifica el número de reserva»).

Los guardarraíles de entrada y de salida se quedan donde están: antes de `interpretar` y después de `redactar`.

**De Ondo, todavía no:** `identificar` (el cliente lo pone la sesión de la API, fase 7); la ficha que recuerda entre
turnos y `reparar` (necesitan memoria, fase 7b); `escalar` y `ya_escalado` (fase 12; hoy solo está el mensaje fijo
«te paso con un compañero»); el MCP del chat (fase 13, extra; el servidor MCP de las herramientas es la pregunta
abierta de abajo); `resumir` (solo sirve para escalar).

**Lo que se mantiene de arriba:** la misma firma que tool calling (`strategy` en `respond()` y el mismo
`AgentAnswer`), la comparación con la batería de TRAVEL-012 y un **examen final nuevo y reservado**, escrito antes de
empezar. También las **citas y el verificador** que quedaban de la fase 6 (TRAVEL-006) se hacen con el RAG, en la
fase 8: las citas `[S#]` / `[D#]` tienen sentido con documentos.

## Pregunta abierta: herramientas en un servidor MCP (2026-11-30, con Mario)

**Qué.** Las herramientas de los nodos (`fixed_query`, `text2sql`, `inform`) como `@mcp.tool()` en un servidor propio
(por ejemplo `travel_mcp/`), como `ondo_mcp/server.py` de Ondo y `06_mcp/02-mcp/Recursos/ebis-calendar-api-mcp/`, en
vez de funciones o `@tool` de LangChain dentro de `agent/`. El profesor lo recomienda como buena práctica: las
herramientas no son del agente (las puede usar otro cliente, como el chat de VS Code, y se prueban solas con MCP
Inspector) y validan en el servidor lo que se les pida. Decisión 6 de `PROYECTO.md`.

**Por qué aquí y no antes.** Con el patrón de Ondo las herramientas **las llama el código, no el modelo**: el código
pasa el `client_id` de la sesión, como Ondo pasa el email ya identificado, y el modelo no puede pedir datos de otro
cliente. Y las consultas fijas (hora prevista, maleta por trayecto, retraso…) son funciones con parámetros cerrados:
el caso típico de una tool MCP. En la fase 7 no se toca: `query_db` lleva dentro la `Session` y la conexión filtrada
(TRAVEL-011).

**A resolver al reescribir el ticket con `plan-ticket`:**
- **El alcance del cliente.** Si otro cliente usa el servidor, `client_id` es un argumento más: el alcance lo tiene
  que imponer el propio servidor (conexión filtrada por cliente, capa 2 de TRAVEL-011) o quedar claro que solo lo
  llama el código del agente.
- **Las métricas.** Hoy viajan en el artefacto de `content_and_artifact` (`QueryDbRun`, `Block`); por MCP solo llega
  lo serializable (resultado estructurado), o las mide el servidor con su propia telemetría.
- **DuckDB en otro proceso**, con su candado, y una sesión MCP abierta mientras funciona el agente (como
  `agente/herramientas.py` de Ondo) para no pagar el arranque en cada llamada.
- **Medirlo**: latencia con y sin MCP en la batería de TRAVEL-012.
