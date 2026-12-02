# TRAVEL-014 · API del chat: hablar con el agente por HTTP

> **Nombres en el código, en inglés:** funciones, clases, variables, constantes, parámetros, archivos, rutas y
> opciones, y también las tools que ve el modelo y sus parámetros (p. ej. `query_db(question)`). Solo los
> comentarios, la documentación y el texto que lee el modelo van en castellano.

| Campo | Valor |
|---|---|
| Tipo | Story |
| Carpeta del proyecto | `travel-agency/` (`api/`) |
| Estado | Hecho (2026-12-02): 21 criterios con test (AC-21 añadido en `tdd`) |
| Creado | 2026-11-29 (borrador) · criterios el 2026-12-02 |
| Etiquetas | api, fase-7, seguridad, observabilidad |

## Historia de usuario

**Como** cliente de Viajes Nimbo, **quiero** hablar con el asistente por HTTP con mi identificador de cliente,
**para que** una web o un canal de chat puedan usar el agente sin lanzar un proceso por pregunta.

## Contexto

La fase 6 está cerrada: el agente (`agent.respond()`) contesta un mensaje suelto, con guardarraíles y medido con su
examen (TRAVEL-012: seguridad 100 %, examen final 67 %). Hoy solo se usa desde la consola (`python -m agent`), que
paga ~5 s de arranque en cada pregunta. La fase 7 lo pone detrás de una API FastAPI con la estructura de
`llm-customer-support-triage/`. Orden decidido con Mario el 2026-11-29: fase 7 (API) → fase 8 (RAG) → TRAVEL-013
(patrón de Ondo).

Lo que ya existe y se usa: `api/` solo tiene el esqueleto de la fase 0 (`app/__init__.py` y un test de importación);
en `contracts/` ya están `AgentAnswer`, `Session`, `ComponentError` y `ApiMetrics` (con `Component.api`); en
`telemetry/`, `span()` y `read_events()`. `respond()` lanza `ComponentError` con `code` (`missing_client`,
`unknown_client`, `ollama_unavailable`, `ollama_timeout`, `model_not_installed`, `ollama_error`) y acaba en
`recursion_limit_reached` con el mensaje fijo «No he podido completar la consulta. Te paso con un compañero del
equipo.». Límite conocido (`agent/AGENTS.md`, «Conexión compartida»): la conexión filtrada por cliente tiene un nombre
fijo, así que dos turnos a la vez sobre la misma conexión se pisarían.

Datos de la última medida del agente (2026-11-29, batería «después»): ~3.900 tokens por turno de media (agente +
text2sql) y latencia p95 de 44 s. Los umbrales de despliegue (`THRESHOLDS` de `agent/evaluation/measure.py`):
latencia p95 40 s y disponibilidad 99 %.

### Estructura de `api/` (orientativa)

Copia las capas de triage (y de su origen, tema 4 `Clases/06`) y el §7 de `PROYECTO.md`, sin lo de la fase 7b.
**Orientativa**: nombres y archivos pueden cambiar al desarrollar con `tdd`; lo que se ejecuta sigue el patrón de
clase. Entre paréntesis, el archivo de triage o de clase del que sale.

```
api/
├── app/
│   ├── main.py              # rutas: cabecera X-Client-Id, validación, ComponentError → HTTP   (main.py de triage)
│   ├── config.py            # .env + config.yml, única fuente de verdad                         (config.py)
│   ├── dto.py               # Pydantic v2: MessageRequest, MessageResponse, HealthResponse,
│   │                        #   TraceResponse, AlertsResponse                                   (dto.py)
│   ├── domain/
│   │   ├── rules.py         # reglas puras: escalado (seguridad, límite de pasos), límite de tokens (business_rules.py)
│   │   └── alerts.py        # alertas(métricas, umbrales) con gravedad                         (deber_base.py, tema 9 S3)
│   ├── session/
│   │   └── store.py         # sesiones en memoria: cliente + trace_id de cada turno             (store.py + manager.py)
│   ├── services/
│   │   ├── chat_service.py  # un turno: sesión → límite → seguridad → agente → escalado → evento (event_service.py)
│   │   ├── agent_service.py # elige agente real o mock                                          (llm_service.py)
│   │   └── alert_service.py # lee los eventos del día y de la semana → domain/alerts.py
│   ├── api_clients/
│   │   ├── agent_client.py  # único módulo que importa agent/                                   (anthropic_client.py)
│   │   └── agent_mock.py    # agente simulado determinista                                     (llm/mock.py)
│   └── middleware.py        # evento api.* (ApiMetrics) de cada petición, raíz de su traza       (observability.py)
├── tests/                   # test_api_*.py (nombres únicos en el workspace)
├── config.yml · Makefile · .env.example · README.md · AGENTS.md
```

Qué no se copia de triage:

| De triage | Aquí | Motivo |
|---|---|---|
| Carpeta `llm/` | No | El LLM no vive en la API: está en `agent/`. Sin `prompts.py`; el mock simula al agente entero y va junto a `agent_client.py` |
| `scripts/check_keys.py`, rotación de claves | No | Modelos locales, sin claves |
| `utils/logger.py` | No | Ya está `telemetry.get_logger` |
| `domain/schemas.py` (`ConversationState`) | No | No hay estado de caso; `AgentAnswer` y `ApiMetrics` ya están en `contracts/` |
| `session/manager.py` con mensajes y resumen | Reducido | Mensajes, resumen y memoria: fase 7b (`session/checkpoint.py`, `compress.py`, `memory.py`) |
| `Dockerfile` | No | Fase 15 |
| `eval/` con casos dorados | No | Fase 10 |

**Pydantic:** los DTO de HTTP (petición y respuesta) van en `api/app/dto.py`, como en triage, y **no** en
`contracts/`: solo los usa la API y nada importa `api`. Se apoyan en `contracts/` sin copiar sus tipos: la respuesta
lleva los campos del `AgentAnswer` que enseña el §7 (`AgentStatus`, `Source`, `Versions`, `AgentMetrics`) más lo que
pone la API (`session_id`, `escalate_to_human`, `escalation_reason`); el cuerpo de error es `ComponentError.as_dict()`;
`/trace` devuelve las métricas de cada evento con sus clases de `contracts/metrics/`. En `contracts/` solo cambia
`ApiMetrics` (es una métrica: la escribe y relee `telemetry` y la leerá `export_mlflow.py`): gana `escalated` y
`escalation_reason` (`safety` / `step_limit`) para AC-20 y la alerta `escalation_rate`.

**Referencias leídas:**
- `llm-customer-support-triage/` entero: `app/{main.py, config.py, dto.py, services/{event_service.py,
  llm_service.py}, llm/mock.py, session/{manager.py, store.py}, utils/{observability.py, logger.py},
  domain/{business_rules.py, schemas.py}}`, `config.yml`, `Makefile`, `tests/`, `eval/run_eval.py`.
- **Tema 4:** `04_api_sdks_ia/Clases/04/app.py` (API con sesiones y `/trace`), `Clases/05/app.py` (mock, versiones,
  `_log_error`, observabilidad) y `Clases/06/` (idéntica a triage).
- **Tema 3:** `03_API_Integracion_servicios/final-proyect/` (solo `README.md`: main → service → API client, y
  `utils/logger.py` con rotación; `main.py` y `config.py` vacíos).
- **Tema 7 S3** (leída al empezar `tdd`): `07_llm_open_source/clase_03/DropLab_sesion_3/practica/sesion_3/asistente/
  api.py` (API FastAPI sobre Ollama: `/salud`, `exception_handler` de `ErrorComponente`) y `ollama.py` (`estado()`:
  `/api/tags` con `timeout=5`).
- **Tema 9 S3:** `Soluciones_sesion3/deber_base.py` (`alertas(métricas, umbrales)`), `codigo_ejercicios/sesion3/
  observabilidad.py` (`metricas`) y `explicacion-09.md` §3 («diseña las alertas») y §8.1 (gravedad, ventana de tiempo,
  falsa alarma por el arranque en frío).
- **Tema 9 S2:** `explicacion-09.md` (LLM10: «no hay límite de coste ni de peticiones por cliente»).
- **Escalado a una persona:** tema 8 S2 (`explicacion-08.md`: al agotar los pasos, «Te paso con un compañero»),
  tema 8 S6 (`servidor_webhook.py`: `escalado_a_humano` si el agente falla), tema 9 S1 (tasa de escalado «ni 0 % ni
  50 %») y tema 10, Ondo (`agente/grafo.py`: nodo `escalar` y la red `PELIGRO`; `ondo_mcp/server.py`:
  `escalar_a_humano`).
- Proyecto: `PROYECTO.md` §7, §8 («Trazas», «Alertas») y §9 (OWASP LLM10), `api/AGENTS.md`, `agent/AGENTS.md`
  (función pública, errores, «Conexión compartida»), `contracts/metrics/api.py`.

**Desvíos respecto al patrón de clase:**
1. **Límite de tokens por cliente y día (LLM10): sin referencia en clase.** Solo aparece como riesgo pendiente en el
   tema 9 S2. Se cuenta en memoria, por cliente y por día UTC.
2. **Cliente en la cabecera `X-Client-Id`**: triage no tiene cliente. Sin login: la cabecera la pondría un sistema
   de autenticación delante.
3. **Sesiones** en memoria como `_SESSIONS` de triage, pero solo con el cliente y el `trace_id` de cada turno: ni
   mensajes ni resumen (fase 7b).
4. **`/trace`** se monta con los eventos de telemetría de cada `trace_id`, no con la lista `session.trace` de triage.
5. **Escalado por seguridad**: solo la red de palabras de Ondo (`PELIGRO`), sin la intención que clasifica el modelo
   (`interpretar`, que llega con TRAVEL-013). Mensaje fijo, sin redactarlo con el modelo y sin crear caso (no hay
   dónde guardarlo). Pedir una persona y no entender, con TRAVEL-013.
6. **Errores** del agente (`ComponentError` con `code`) en vez de las excepciones de Anthropic; sin rotación de claves.
7. **Telemetría** con `span()` y `ApiMetrics` en vez de `build_observability_event` + `write_jsonl`.
8. **Mock** del agente entero (`respond()`), no de la llamada al modelo.
9. **`Makefile`** con `uv` del workspace en vez de `.venv` + `requirements.txt`; puerto 8200.
10. **Alertas** con gravedad y ventana de tiempo (el día frente a la media de la semana) y sin el arranque en frío,
    como corrige el §8 sobre `deber_base.py`; se consultan con un endpoint en vez de un comando.
11. Sin `/demo/stream`, `GET /cases` ni `DELETE` de triage.
12. **Errores como triage, con código** (acordado al empezar `tdd`, 2026-12-02): un diccionario `code → HTTP` (en vez
    de un `except` por excepción de Anthropic) y el cuerpo de triage, `{"detail": {code, component, message}}`. En el
    cierre, el `except` repetido en cada ruta pasó a un solo `@app.exception_handler(ComponentError)`, como
    `error_componente` de `asistente/api.py` del tema 7 S3.
13. **Dependencias nuevas** en `travel-api`: `fastapi`, `uvicorn[standard]` y `pyyaml` (las de triage), `requests`
    (la comprobación de Ollama del tema 7) y `httpx` (lo usa `TestClient`).
14. **`config.py` sin `python-dotenv`**: solo lee `config.yml`. En este proyecto ningún paquete carga su `.env`
    (se usa `--env-file`).
15. **`/health` comprueba Ollama con `/api/tags`**, como `estado()` de `ollama.py` del tema 7 S3: triage no lo
    comprueba. No es referencia de la fila 7 de la hoja de ruta.
16. **En los tests**, los escenarios que el mock no da (límite de pasos, errores de Ollama, cliente que no existe)
    sustituyen al agente en `api_clients/agent_client.py`, la frontera con `agent/`. El camino normal usa el mock
    determinista de `config.yml`, como triage.
17. **El evento `api` lo escribe un middleware HTTP** (`@app.middleware("http")`, acordado en el ciclo de AC-20,
    2026-12-02), no cada ruta como `_log_error` en tema 4 `Clases/05/app.py` y triage. En clase solo hay middleware
    de CORS (`03_API_Integracion_servicios/03_mi_api.py`). Así todas las peticiones dejan su evento, también los 422
    de Pydantic y los 404, con el código y los tamaños reales. Lo que solo sabe el turno (si se escaló) lo deja la
    ruta en `request.state`.

## Alcance

**Dentro**
- `api/` con las capas de triage (estructura orientativa de arriba), `config.yml`, `.env.example` y `Makefile`.
- `GET /health`, `POST /sessions/{session_id}/messages`, `GET /sessions/{session_id}/trace` y `GET /alerts`.
- Cliente en la cabecera `X-Client-Id`; la sesión se queda con el cliente de su primer mensaje.
- Límite de 50.000 tokens por cliente y día (LLM10), en `config.yml`.
- `escalate_to_human` y `escalation_reason`: por seguridad (red de palabras) y por límite de pasos.
- Errores del agente traducidos a códigos HTTP.
- Alertas del §8 con gravedad y ventana de un día frente a la semana, umbrales en `config.yml`.
- Agente simulado determinista para los tests.

**Fuera**
- Historial, compresión y memoria por cliente (`/history`, `DELETE` con extracción, `/clients/{id}/memory`,
  `GET /sessions`): fase 7b.
- RAG y documentos: fase 8.
- Escalar por pedir una persona o por no entender, y crear un caso `CASO-NNNN`: TRAVEL-013 (patrón de Ondo).
- Cancelaciones con aprobación y su alerta: fase 12.
- Docker: fase 15. Casos dorados de extremo a extremo (`eval/`): fase 10.
- Calentar el modelo al arrancar la API (`keep_alive`).
- Login o autenticación real.

## Criterios de aceptación

### Camino feliz

**AC-1 — Un mensaje se responde con el cliente de la cabecera**
- **Dado** el agente simulado y el cliente C-001, que existe
- **Cuando** llega `POST /sessions/s-001/messages` con `X-Client-Id: C-001` y `{"message": "¿Qué reservas tengo?"}`
- **Entonces** la API responde 200 con `session_id: "s-001"`, `answer`, `status`, `answered_without_data`,
  `sources`, `tools_used`, `escalate_to_human: false`, `escalation_reason: null`, `versions`, `trace_id` y `metrics`
- **Y** el agente recibe C-001 como cliente de la sesión

**AC-2 — La salud dice el estado de la API y de sus dependencias**
- **Dada** la API en marcha con Ollama parado
- **Cuando** llega `GET /health`
- **Entonces** la API responde 200 con `status: "ok"`, `use_mock`, las versiones (`prompt_version`, `rules_version`)
  y el estado de la base (`ok`) y de Ollama (`unavailable`; `mock` en modo simulado)

**AC-3 — La traza de una sesión trae los eventos de cada turno**
- **Dada** la sesión s-001 de C-001 con dos turnos respondidos
- **Cuando** llega `GET /sessions/s-001/trace` con `X-Client-Id: C-001`
- **Entonces** la API responde 200 con una entrada por turno, en el orden en que llegaron, cada una con su `trace_id`
  y sus eventos (API, agente, llamadas al modelo, text2sql) con sus métricas, ordenados por inicio
- **Y** ningún evento lleva el texto de la pregunta ni de la respuesta

**AC-4 — Cada alerta salta con su señal y su gravedad**
- **Dados** los eventos de hoy y los de los 7 días anteriores
- **Cuando** llega `GET /alerts`
- **Entonces** la API responde 200 con una alerta (`signal`, `severity`, mensaje) por cada condición que se cumpla:

  | `signal` | Salta cuando (eventos de hoy) | `severity` |
  |---|---|---|
  | `latency_p95` | latencia p95 de los turnos > 40 s | `daily` |
  | `availability` | turnos sin error técnico ni `recursion_limit_reached` < 99 % | `daily`; `urgent` si hoy hubo algún `ollama_unavailable` |
  | `blocks` | bloqueos de guardarraíles ≥ 3 **y** ≥ 3 × la media diaria de los 7 días anteriores | `urgent` |
  | `escalation_rate` | con 10 turnos o más, turnos escalados = 0 % o > 50 % | `daily` |
  | `tokens` | tokens del día (agente + text2sql) ≥ 3 × la media diaria de los 7 días anteriores | `urgent` |

### Casos límite

**AC-5 — Un mensaje de seguridad escala sin llamar al agente**
- **Dado** el cliente C-001
- **Cuando** escribe «Hemos tenido un accidente y mi hijo está herido»
- **Entonces** la API responde 200 con `escalate_to_human: true`, `escalation_reason: "safety"`, `tools_used` vacío
  y el mensaje fijo «Si estás en peligro o hay heridos, llama ya al 112 o al número de emergencias del país. Paso tu
  consulta a una persona del equipo con prioridad.»
- **Y** no se llama al agente ni se suman tokens al cliente

  Palabras que lo activan (sin distinguir mayúsculas; acordadas con Mario el 2026-12-02): accidente, herid-, hospital,
  emergencia, urgencia médica, ambulancia, robo / robad- / atraco, agresión, incendio / fuego, terremoto, evacua-,
  atentado, 112. Con o sin tilde; «robo» y «112» solo como palabra suelta (no saltan con «robot», el vuelo IB1122 ni
  la reserva R-1120).

**AC-6 — Llegar al límite de pasos escala a una persona**
- **Dado** un turno en el que el agente acaba en `recursion_limit_reached`
- **Cuando** la API devuelve la respuesta
- **Entonces** responde 200 con `escalate_to_human: true`, `escalation_reason: "step_limit"` y el mensaje fijo del
  agente

**AC-7 — El turno que cruza el límite de tokens se contesta**
- **Dado** C-001 con 49.000 tokens gastados hoy
- **Cuando** envía un mensaje cuyo turno gasta 1.500 tokens
- **Entonces** la API responde 200
- **Y** C-001 queda con 50.500 tokens contados hoy

**AC-8 — El límite es de cada cliente y de cada día**
- **Dado** C-001 con el límite agotado hoy
- **Cuando** C-002 envía un mensaje, y cuando C-001 lo envía al día siguiente (UTC)
- **Entonces** los dos reciben 200

**AC-9 — Dos turnos a la vez de clientes distintos no se mezclan**
- **Dados** C-001 en la sesión s-001 y C-002 en la sesión s-002
- **Cuando** los dos envían un mensaje al mismo tiempo
- **Entonces** los dos reciben 200
- **Y** las filas que ve cada turno son solo de su cliente

  **El problema.** Para que un cliente solo vea lo suyo (capa 2 de TRAVEL-011), el agente crea en cada turno, sobre
  la conexión de DuckDB, un esquema con un nombre **fijo** (`client_filtered`) con vistas que solo enseñan las filas
  de ese cliente, text2sql consulta esas vistas y el esquema se borra al acabar. En la consola nunca hay dos turnos a
  la vez; en la API sí (FastAPI atiende peticiones en paralelo). Con una sola conexión compartida:

  ```
  C-001: crea client_filtered (vistas de C-001) ──── consulta ──────────── borra
  C-002:          crea client_filtered (vistas de C-002) ── consulta ── borra
                         ↑ pisa las vistas de C-001: su consulta puede ver filas de C-002
                                                              ↑ o C-001 falla porque C-002 ya lo borró
  ```

  Es una fuga de datos entre clientes, justo lo que evitan los guardarraíles.

  **Soluciones candidatas** (ninguna tiene referencia en clase; irá como desvío):

  | | Cerrojo alrededor del turno | Una conexión por turno |
  |---|---|---|
  | Qué hace | Los turnos van de uno en uno: el segundo espera a que acabe el primero (`threading.Lock`, como el que ya tiene `agent` alrededor de `ask()`) | Cada turno abre su propia DuckDB (`open_db()`) y tiene su propio `client_filtered` |
  | Coste | Si dos clientes escriben a la vez, el segundo espera el turno entero del primero (~15-40 s) | 0,21 s por turno con `data/` (medido el 2026-12-02); el esquema de text2sql sale de su caché por huella |
  | Paralelo real | No | Sí en la base (Ollama en la GTX 1650 atiende un modelo cada vez de todas formas) |

  **Decidido con Mario en su ciclo de `tdd` (2026-12-02): una conexión por turno.** Se investigaron también el
  semáforo de UMBRA (tema 5, `07-RAG/src/umbra/api/server.py`: `BoundedSemaphore(1)` y 429 si está ocupado), un
  nombre de esquema por turno sobre una conexión compartida (toca `database/client_filter.py` y DuckDB puede dar
  conflictos de catálogo con DDL en paralelo) y un pool de conexiones (sin referencia; el ahorro no se nota frente a
  15-40 s de modelo). Cada turno abre su DuckDB en memoria (`open_db()`), que es una base independiente con su propio
  esquema filtrado. Los dos turnos de dos clientes van en paralelo en la base; Ollama los atiende de uno en uno.

**AC-10 — Sin eventos no hay alertas**
- **Dado** un día sin eventos
- **Cuando** llega `GET /alerts`
- **Entonces** la API responde 200 con la lista de alertas vacía

**AC-11 — El arranque en frío no cuenta para la latencia**
- **Dados** hoy 10 turnos de 20 s y uno de 90 s marcado con `cold_start`
- **Cuando** llega `GET /alerts`
- **Entonces** no hay alerta `latency_p95`

### Errores

**AC-12 — Sin cabecera de cliente no hay chat**
- **Dado** un mensaje sin la cabecera `X-Client-Id`
- **Cuando** llega a `POST /sessions/s-001/messages`
- **Entonces** la API responde 401 con `detail.code: "missing_client"`
- **Y** no se llama al agente ni se crea la sesión

**AC-13 — Un cliente que no existe no tiene chat**
- **Dado** `X-Client-Id: C-9999`, que no existe
- **Cuando** envía un mensaje
- **Entonces** la API responde 401 con `detail.code: "unknown_client"`
- **Y** la sesión no se crea

**AC-14 — La sesión de otro cliente no se puede usar**
- **Dada** la sesión s-001 de C-001
- **Cuando** C-002 envía un mensaje a s-001 o pide `GET /sessions/s-001/trace`
- **Entonces** la API responde 403 con `detail.code: "session_belongs_to_another_client"`
- **Y** no se llama al agente y la sesión no cambia

**AC-15 — Con el límite de tokens agotado no se llama al agente**
- **Dado** C-001 con 50.000 tokens o más gastados hoy
- **Cuando** envía un mensaje que no es de seguridad
- **Entonces** la API responde 429 con `detail.code: "daily_token_limit"`
- **Y** no se llama al agente ni cambian sus tokens

**AC-16 — Un mensaje vacío se rechaza**
- **Dado** C-001
- **Cuando** envía `{"message": ""}` o un mensaje con solo espacios (`"   "`)
- **Entonces** la API responde 422 (el de solo espacios, con `detail.code: "empty_question"`: lo detecta el agente al
  quitar los espacios, como `PREGUNTA_VACIA: 422` en `ESTADO_HTTP` del tema 7 S3)
- **Y** la sesión no cambia

**AC-17 — La traza de una sesión que no existe da 404**
- **Dado** que no hay ninguna sesión s-404
- **Cuando** llega `GET /sessions/s-404/trace` con `X-Client-Id: C-001`
- **Entonces** la API responde 404 con `detail.code: "session_not_found"` (el código la distingue de una ruta que no
  existe, que también da 404)

**AC-18 — Los errores del agente se traducen a códigos HTTP**
- **Dado** un turno en el que el agente lanza `ComponentError`
- **Cuando** la API lo recibe
- **Entonces** responde con el código HTTP de su `code` y el cuerpo `{"detail": {code, component, message}}` (como
  triage: `HTTPException` en la ruta, con `detail=exc.as_dict()`):

  | `code` | HTTP |
  |---|---|
  | `ollama_unavailable` | 503 |
  | `ollama_timeout` | 504 |
  | `model_not_installed`, `ollama_error` | 502 |

- **Y** se escribe el evento de la API con `status: "error"` y al cliente solo se le suman los tokens que el turno
  llegó a gastar antes de fallar (0 si falló antes de llamar al modelo): si no, repetir peticiones que fallan
  saltaría el límite (cambiado en el cierre, 2026-12-02)

**AC-21 — Un segundo mensaje mientras hay un turno en marcha se rechaza** (añadido en el ciclo de AC-9, 2026-12-02)
- **Dado** C-001 con un turno en marcha en la sesión s-001
- **Cuando** C-001 envía otro mensaje (en s-001 o en otra sesión) o C-002 escribe en s-001 antes de que acabe
- **Entonces** la API responde 429 con `detail.code: "turn_in_progress"` y «Ya estoy contestando tu mensaje anterior.
  Espera a la respuesta y vuelve a escribir.»
- **Y** no se llama al agente, la sesión no cambia y no se suman tokens

  Un turno a la vez por cliente y por sesión, como `busy.acquire(blocking=False)` → 429 de UMBRA (tema 5), pero sin
  cerrar la API entera: dos clientes en dos sesiones siguen en paralelo (AC-9). Así no se pierden sumas de tokens de
  un mismo cliente ni dos clientes estrenan a la vez la misma sesión.

### No funcionales

**AC-19 — En modo simulado no hace falta Ollama**
- **Dado** `agent.use_mock: true` en `config.yml` y Ollama parado
- **Cuando** se pasa `make test`
- **Entonces** todos los tests de `api/` pasan
- **Y** el mismo mensaje da siempre la misma respuesta y los mismos tokens

**AC-20 — Cada petición deja un evento de la API, raíz de su traza**
- **Dada** cualquier petición a la API
- **Cuando** termina
- **Entonces** se escribe un evento `api` (`ApiMetrics`) con el endpoint, el método, el código HTTP, la sesión y, en
  los mensajes, si se escaló y por qué
- **Y** en un mensaje respondido por el agente, ese evento es la raíz de la traza (`parent_span_id` nulo) y el evento
  `agent.respond` cuelga de él (`parent_span_id` = el `span_id` del evento `api`), para que la fase 11
  (`export_mlflow.py`) monte el árbol de MLflow Tracing sin cambiar la API
- **Y** el evento no guarda el texto del mensaje ni el `client_id`
- **Y** un error inesperado (un 500 que no es un `ComponentError`) también deja su evento `api`, con
  `status_code: 500` y `status: "error"`, y cuenta como turno caído en la alerta de disponibilidad (añadido en el
  cierre, 2026-12-02)

## Definición de hecho

- [x] Cada AC cubierto por un test automático en verde (modo mock, sin Ollama): 73 tests en `api/tests`
- [x] Toda la suite del proyecto en verde (`uv run pytest`)
- [x] `uv run ruff check .`, `uv run ruff format .` y `uv run ty check` en verde
- [x] `api/AGENTS.md`, `AGENTS.md` raíz (fila 7) y la fila de `docs/AGENTS.md` actualizados
- [x] Commits sin atribución a la IA

## Supuestos y preguntas abiertas

**Supuestos**
- **Decidido con Mario el 2026-12-02:** endpoints `/health`, mensajes y `/trace` (más `/alerts`); cliente en la
  cabecera `X-Client-Id`; 401 sin cabecera o con un cliente que no existe, y 403 con la sesión de otro; límite de
  50.000 tokens por cliente y día contado en memoria; alertas por endpoint y en este mismo ticket (20 criterios,
  sin partir); escalado por seguridad (red de palabras de Ondo) y por límite de pasos, con mensaje fijo y sin crear
  caso; las palabras y el mensaje de AC-5; el mínimo de 10 turnos de `escalation_rate`; el ×3 de `blocks`;
  `/alerts` sin cliente; la estructura de `api/` como orientativa.
- El recuento de tokens vive en memoria: si se reinicia la API, vuelve a 0 (como las sesiones de triage).
- El día es el día UTC, como los archivos de eventos de `telemetry/`.
- Los tokens de un turno son los del agente más los de text2sql de su traza, como los mide `agent.evaluation`.
- La sesión se crea con su primer mensaje (`get_or_create_session` de triage); no hay endpoint para crearla.
- El mensaje de seguridad se contesta aunque el cliente tenga el límite agotado: no gasta tokens y hay que pasarlo a
  una persona.
- La API no corta mensajes largos: el guardarraíl de entrada del agente ya para los de más de 2.000 caracteres.
- La respuesta no lleva `observations`, `tool_arguments` ni `blocks` del `AgentAnswer`: son la evidencia de la
  evaluación, no algo para el cliente.
- `/trace` pide el mismo cliente que la sesión, como los mensajes.
- Los umbrales de latencia (40 s) y disponibilidad (99 %) son los de `THRESHOLDS` de la evaluación del agente,
  copiados a `config.yml` de la API.

**Preguntas abiertas**
- AC-9: la solución (cerrojo, conexión por turno u otra) se decide en su ciclo de `tdd`, tras investigar otras
  opciones (ver el AC). Se prueba con el agente real y el Ollama falso de `agent/tests/fake_ollama_server.py`, no con
  el mock de `respond()`.
