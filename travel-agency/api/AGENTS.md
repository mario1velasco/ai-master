# AGENTS.md — `api/`

> Estado: **fase 7 hecha (TRAVEL-014, 2026-12-02)**. La API del chat: un cliente habla con el agente por HTTP, con
> sesiones en memoria, límite de tokens por cliente y día (LLM10), escalado a una persona, traza por turno y alertas.
> Sin memoria ni historial: eso es la fase 7b.

## Propósito

HTTP, sesiones, observabilidad y errores, con las capas de `llm-customer-support-triage/` (paquete `app/`, sin
`src/`). El LLM no vive aquí: cada turno lo contesta `agent.respond()` (`PROYECTO.md` §7).

Depende de: `contracts`, `telemetry`, `agent`, `database` (abre la base de cada turno). **No** de `evaluation/`: es
para los exámenes, no para lo que corre en cada petición.

## Probarla

- Con `make` y `curl`: [`docs/probar-con-make.md`](docs/probar-con-make.md).
- Con Postman: [`docs/probar-con-postman.md`](docs/probar-con-postman.md) y la colección de [`docs/postman/`](docs/postman/).

```bash
cd api && make install && make dev    # http://127.0.0.1:8200 (y /docs)
make test                             # sin Ollama: el agente simulado
make check                            # ruff y ty
```

`make dev` y `make run` cargan `api/.env` si existe (copia de `.env.example`: las variables de Ollama del agente) y
corren en la raíz `travel-agency/`, para que los eventos caigan en `logs/` junto a los del agente y text2sql.

## Al añadir o cambiar un endpoint: la colección de Postman

**Cada endpoint nuevo se añade a la colección de Postman** (`docs/postman/travel-agency-api.postman_collection.json`)
en el mismo cambio, no después. Es el tutorial con el que se prueba la API: un endpoint que no está ahí no se sabe
probar.

1. **Una subcarpeta nueva para el endpoint**, con el número siguiente (p. ej. `6. Memoria`), y en su descripción
   (pestaña **Docs**, en Markdown) para qué sirve el endpoint, qué necesita antes (otra petición, una sesión, Ollama)
   y en qué orden lanzar sus peticiones.
2. **Una petición por caso que se quiera ver**: el normal y, si los tiene, sus variantes y sus errores propios
   (p. ej. «sin sesión: 404»). Cada una con su descripción detallada, como las que ya hay:
   - **Qué hace** (o qué prueba);
   - **Cómo lanzarla**, paso a paso: cabeceras, cuerpo (y qué cambiar para probar otra cosa) y qué debe existir antes;
   - **Qué mirar en la respuesta**: un ejemplo del JSON y una tabla con lo que significa cada campo;
   - **Prueba tú**: qué cambiar para ver otro comportamiento;
   - **Si falla**: los códigos de error que puede dar y por qué.
3. **Un test de Postman** en cada petición (pestaña **Scripts → Post-response**) que compruebe el código HTTP y el
   dato clave (`detail.code` en los errores).
4. **Las variables** que haga falta en el entorno (`docs/postman/travel-agency-local.postman_environment.json`),
   nunca valores escritos a mano en la URL si ya hay una variable.
5. **Actualizar** la tabla de carpetas de `docs/probar-con-postman.md`, la descripción general de la colección (el
   «Orden recomendado») y la tabla de [Endpoints](#endpoints) de aquí.
6. **Comprobarlo** contra una API simulada aparte (otro puerto y otra carpeta de logs, sin tocar `config.yml` ni la
   API que pueda estar en marcha en el 8200): cada petición tiene que devolver el código que espera su test.

La colección se puede editar en Postman y exportar encima del archivo (**Export → Collection v2.1**), o directamente
en el JSON. Si se cambia un endpoint (ruta, cuerpo, respuesta o errores), se actualizan también sus peticiones y su
descripción.

## Endpoints

| Petición | Qué hace | Errores |
|---|---|---|
| `GET /health` | Estado, versiones, base (`ok`/`error`) y Ollama (`ok`/`unavailable`/`mock`, con `/api/tags`) | — |
| `POST /sessions/{id}/messages` | Un turno del chat. Cabecera `X-Client-Id` | 401, 403, 422, 429, 502-504 |
| `GET /sessions/{id}/trace` | Los eventos de cada turno de la sesión (sin textos). Mismo cliente | 401, 403, 404 |
| `GET /alerts` | Las alertas de hoy con su gravedad (`urgent` / `daily`). Sin cliente | — |

Cuerpo de error: `{"detail": {"code", "component", "message"}}`, con el código HTTP de `HTTP_STATUS` en `main.py`.

## Archivos clave

```
app/
├── main.py              # rutas, `require_client` (Depends), `HTTP_STATUS` y el manejador de ComponentError
├── middleware.py        # el evento `api` (ApiMetrics) de cada petición, raíz de su traza
├── config.py            # config.yml (sin dotenv): mock, versiones, límite de tokens, umbrales de alertas
├── dto.py               # MessageRequest/Response, HealthResponse, TraceResponse, AlertsResponse
├── events.py            # los eventos de un día o de unas trazas (api, agent, text2sql, rag)
├── domain/
│   ├── rules.py         # escalado (seguridad: red `DANGER`; límite de pasos), límite de tokens, qué es un token
│   └── alerts.py        # `day_metrics(events)` y `alerts(hoy, semana, umbrales)`
├── session/
│   ├── store.py         # sesiones en memoria: cliente, día de inicio y `trace_id` de cada turno
│   ├── token_usage.py   # tokens por cliente y día UTC, en memoria
│   └── turns.py         # un turno a la vez por cliente y por sesión (429 turn_in_progress)
├── services/            # chat_service (el turno), agent_service (real o mock), trace_service, alert_service
└── api_clients/
    ├── agent_client.py  # único módulo que llama al agente: una base DuckDB por turno
    └── agent_mock.py    # agente simulado determinista: agent.respond + llm.agent con 1.000 + 500 tokens
config.yml · Makefile · .env.example · docs/
```

## Un turno

`POST /sessions/{id}/messages` (`chat_service.process_message`):

1. **Un turno a la vez** por cliente y por sesión; si no, 429 `turn_in_progress`.
2. **Dueño**: una sesión es del cliente que la empezó; si no, 403.
3. **Seguridad**: si el mensaje habla de un peligro (`DANGER`, como `PELIGRO` de Ondo), se contesta con el mensaje
   fijo del 112 y `escalation_reason: safety`, sin llamar al agente ni gastar tokens.
4. **Límite**: con 50.000 tokens gastados hoy, 429 `daily_token_limit`. El turno que lo cruza se contesta entero.
5. **Agente** (real o simulado, según `agent.use_mock` de `config.yml`) con una base propia del turno.
6. **Tokens** del turno: los `LlmCallMetrics` de su traza (agente y text2sql).
7. **Escalado** por límite de pasos (`recursion_limit_reached` → `step_limit`).
8. La sesión se crea o se completa solo si el turno sale bien.

## Decisiones y trampas

- **Solo se importa lo público de otros paquetes**: `agent` exporta `respond`, `PROMPT_VERSION` y `base_url`.
- **Una conexión DuckDB por turno** (AC-9): el filtro por cliente del agente crea un esquema con nombre fijo sobre la
  conexión; con una compartida, dos clientes a la vez se pisarían. Cuesta ~0,2 s por turno.
- **Todo en memoria** (sesiones, tokens, turnos en marcha): se pierde al reiniciar y no vale con varios workers de
  uvicorn. Para eso harían falta un almacén compartido (fase 7b: SQLite).
- **El evento `api` lo escribe un middleware** (desvío 17), no cada ruta: así también los 422 y los 404 dejan
  evento. Lo que solo sabe el turno (escalado, código de error) lo deja la ruta en `request.state`. Solo los 5xx son
  `status: error`; los 4xx son fallos del cliente.
- **Los tests** sustituyen al agente en `api_clients/agent_client.py` (la frontera con `agent/`) para los casos que el
  mock no da: errores de Ollama, cliente que no existe, límite de pasos, turnos a la vez.
- **Umbrales de alertas** en `config.yml`: latencia y disponibilidad son copia de `THRESHOLDS` de `agent.evaluation`;
  si cambian allí, cámbialos aquí.
- **Respuesta síncrona**: la conexión queda abierta hasta que el agente acaba (15-40 s). Un proxy delante suele cortar
  a los 60 s.
- Las sesiones **no** son la ventana deslizante de triage: la memoria y el historial van en la fase 7b (hilo con
  checkpoint en SQLite, compresión por tokens y memoria por cliente, tema 8 S4; `PROYECTO.md` §7).
