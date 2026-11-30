# TRAVEL-014 · API del chat: hablar con el agente por HTTP

> **Nombres en el código, en inglés:** funciones, clases, variables, constantes, parámetros, archivos, rutas y
> opciones, y también las tools que ve el modelo y sus parámetros (p. ej. `query_db(question)`). Solo los
> comentarios, la documentación y el texto que lee el modelo van en castellano.

| Campo | Valor |
|---|---|
| Tipo | Story |
| Carpeta del proyecto | `travel-agency/` (`api/`) |
| Estado | **Borrador sin criterios** (2026-11-29): solo el punto de partida, para retomarlo con `plan-ticket` |
| Creado | 2026-11-29 |
| Etiquetas | api, fase-7 |

## Para retomarlo (2026-11-30)

Se abrió el 2026-11-29, al cerrar la fase 6, y se quedó aquí: **ni preguntas ni criterios todavía**. Pasos de
`plan-ticket` que faltan:

1. Leer **enteras** las referencias de la fila 7 de `AGENTS.md` (abajo, *Referencias por leer*) y `api/AGENTS.md`.
2. Ver qué hay en `api/`: hoy solo el esqueleto de la fase 0 (`app/__init__.py` vacío y `tests/test_app_import.py`).
3. Hacerle a Mario las preguntas abiertas (abajo), como mucho 4 por ronda.
4. Escribir la historia definitiva, el alcance y los criterios (camino feliz → casos límite → errores → no
   funcionales), y revisarlos con él hasta que esté de acuerdo.

## Historia de usuario

*(Borrador, a confirmar.)* **Como** cliente de Viajes Nimbo, **quiero** hablar con el asistente por HTTP con mi
sesión, **para que** una web o un canal de chat puedan usar el agente sin lanzar un proceso por pregunta.

## Contexto

La fase 6 está cerrada: el agente (`agent.respond()`) contesta un mensaje suelto, con guardarraíles y medido con su
examen (TRAVEL-012: seguridad 100 %, examen final 67 %). Hoy solo se usa desde la consola (`python -m agent`), que
paga ~5 s de arranque en cada pregunta. La fase 7 lo pone detrás de una API FastAPI con la estructura de
`llm-customer-support-triage/`. Orden decidido con Mario el 2026-11-29: fase 7 (API) → fase 8 (RAG) → TRAVEL-013
(patrón de Ondo).

Lo que ya dice el diseño:
- **`PROYECTO.md` §7** (*Backend FastAPI*): estructura de `api/` (capas de triage, `config.yml` y `.env`, mock
  determinista), endpoints `GET /health`, `POST /sessions/{session_id}/messages`, `GET /sessions/{session_id}/history`,
  `GET /sessions/{session_id}/trace` y `DELETE /sessions/{session_id}`. **El LLM no vive en la API**: la API llama
  al paquete `agent/`.
- **`PROYECTO.md` §10, fila 7:** entregable «`api/` estilo triage, mock incluido, `/trace`; límite de peticiones por
  cliente (LLM10) y alertas (sección 8)»; se comprueba con `make test` (mock) y prueba manual con `curl`.
- **Fila 7 de `AGENTS.md`:** copiar la estructura de triage; **las sesiones no se copian de triage** (ventana
  deslizante): la memoria va en la fase 7b. Del tema 9: límite de peticiones o de coste por cliente (LLM10) y
  alertas con gravedad y ventana de un día. **Sin `cliente_id` no hay chat** (decisión 3).
- **De TRAVEL-011 y TRAVEL-012:** el cliente lo pone la sesión, no el modelo (por eso Ondo `identificar` no hace
  falta); la conexión filtrada de la capa 2 tiene un nombre fijo, así que la API tendrá que abrir **una conexión por
  sesión** o por turno (límite conocido de `agent/AGENTS.md`, «Conexión compartida»).

**Referencias por leer** (de la fila 7 de `AGENTS.md`; aún sin leer):
- `llm-customer-support-triage/` entero (capas, sesiones, mock, `Makefile`).
- **Tema 4:** `04_api_sdks_ia/Clases/04` → `05` → `06` (de dónde sale triage).
- **Tema 3:** `03_API_Integracion_servicios/final-proyect/`.
- **Tema 9 S3** (alertas): `09_evaluacion_fiabilidad_seguridad/03_evalucacion_control_fiabilidad_seguridad/
  Soluciones_sesion3/deber_base.py` y la actividad «diseña las alertas» de su `explicacion-09.md`.
- Proyecto: `PROYECTO.md` §7 y §8 («Alertas»), `api/AGENTS.md`, `agent/AGENTS.md` (función pública y errores).

**Desvíos respecto al patrón de clase:** por decidir al leer las referencias. Ya se sabe uno: las sesiones de triage
(ventana deslizante) no se copian; en esta fase la sesión solo lleva el cliente, y la memoria es de la fase 7b.

## Alcance

*(Borrador, a confirmar con Mario.)*

**Dentro (candidato)**
- `api/` con las capas de triage, `config.yml`, `.env.example` y `Makefile`.
- `GET /health` y `POST /sessions/{session_id}/messages` (con el cliente de la sesión).
- `GET /sessions/{session_id}/trace` (lo pide la fila 7).
- Mock determinista del agente para los tests y CI.
- Errores del agente (`ComponentError`) traducidos a códigos HTTP.
- Límite de peticiones o de coste por cliente (LLM10) y alertas (§8).

**Fuera (candidato)**
- Historial, compresión y memoria por cliente (`/history`, `DELETE` con extracción): fase 7b.
- RAG y documentos: fase 8.
- Cancelaciones con aprobación: fase 12.
- Docker: fase 15.

## Criterios de aceptación

Pendientes: se escriben tras leer las referencias y responder las preguntas abiertas.

### Camino feliz

Pendiente.

### Casos límite

Pendiente.

### Errores

Pendiente.

### No funcionales

Pendiente.

## Definición de hecho

- [ ] Cada AC cubierto por un test automático en verde (modo mock, sin Ollama)
- [ ] Toda la suite del proyecto en verde (`uv run pytest`)
- [ ] `uv run ruff check .`, `uv run ruff format .` y `uv run ty check` en verde
- [ ] `api/AGENTS.md`, `AGENTS.md` raíz (fila 7) y la fila de `docs/AGENTS.md` actualizados
- [ ] Commits sin atribución a la IA

## Supuestos y preguntas abiertas

**Supuestos**
- Número 014: el siguiente libre en `docs/tickets/`. Destino por defecto, `travel-agency/docs/tickets/` (no se
  preguntó: Mario se iba).

**Preguntas abiertas** (para la primera ronda de mañana)
- ¿`/trace` y `/health` entran en este ticket, o primero solo `POST /messages`?
- ¿Cómo llega el cliente a la sesión sin login? Por ejemplo, en el cuerpo de la petición, en una cabecera o al crear
  la sesión.
- El límite por cliente (LLM10): ¿por número de peticiones o por coste (tokens), y con qué ventana?
- Las alertas (§8): ¿entran aquí o en un ticket aparte de la fase 7?
- ¿Conexión a DuckDB por sesión o por turno? Es el límite de «Conexión compartida» de `agent/AGENTS.md`.
- ¿El modelo real se calienta al arrancar la API (`keep_alive`), o se paga el arranque en frío en la primera
  pregunta?
