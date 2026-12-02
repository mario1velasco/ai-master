# Probar la API con `make`

La API del chat (TRAVEL-014) recibe un mensaje de un cliente, se lo pasa al agente y devuelve su respuesta. Este
tutorial la levanta en tu máquina y la prueba con `curl`: primero **sin Ollama** (agente simulado, respuesta al
instante) y después **con el agente de verdad**.

Si prefieres hacer clic en vez de escribir comandos, mira [probar-con-postman.md](probar-con-postman.md): son las
mismas peticiones.

## Qué tiene la API

| Petición | Para qué |
|---|---|
| `GET /health` | ¿Está viva? ¿Responden la base y Ollama? |
| `POST /sessions/{id}/messages` | Hablar con el agente. Cabecera `X-Client-Id` obligatoria |
| `GET /sessions/{id}/trace` | Qué pasó en cada turno de la sesión: pasos, tiempos y tokens (sin textos) |
| `GET /alerts` | Las alertas de hoy (latencia, errores, bloqueos, escalados, tokens) |

Y una página para probarla desde el navegador: **http://127.0.0.1:8200/docs**.

## 1. Preparar (una vez)

Desde la carpeta `travel-agency/api/`:

```bash
make install                  # uv sync del workspace
cp .env.example .env          # las variables de Ollama; `make dev` lo carga si existe
```

## 2. Sin Ollama: el agente simulado

Sirve para ver que todo funciona sin esperar al modelo. En `api/config.yml`, cambia:

```yaml
agent:
  use_mock: true
```

Levanta la API (se queda ocupando la terminal; las peticiones van en otra):

```bash
make dev                      # http://127.0.0.1:8200, se reinicia sola si cambias el código
```

Prueba en otra terminal:

```bash
curl http://127.0.0.1:8200/health
# {"status":"ok", …, "use_mock":true, "database":"ok", "ollama":"mock"}

curl -X POST http://127.0.0.1:8200/sessions/s-001/messages \
     -H "X-Client-Id: C-001" -H "Content-Type: application/json" \
     -d '{"message": "¿Qué reservas tengo?"}'
# {"session_id":"s-001", "answer":"Respuesta simulada para C-001.", "status":"ok", "escalate_to_human":false, …}

curl http://127.0.0.1:8200/sessions/s-001/trace -H "X-Client-Id: C-001"
# un turno con tres eventos: api.post_message → agent.respond → llm.agent

curl http://127.0.0.1:8200/alerts
# {"alerts":[]}
```

**Antes de seguir, deja `use_mock: false`** en `config.yml`: es el valor que va en git.

## 3. Con el agente de verdad

Ollama tiene que estar en marcha y con el modelo descargado:

```bash
ollama pull qwen3:4b-instruct     # solo la primera vez
ollama ps                         # ¿está arrancado?
```

Con `use_mock: false`, levanta la API:

```bash
make dev
curl http://127.0.0.1:8200/health          # "ollama":"ok". Si dice "unavailable", Ollama no responde
```

Pregunta como un cliente:

```bash
curl -X POST http://127.0.0.1:8200/sessions/s-001/messages \
     -H "X-Client-Id: C-001" -H "Content-Type: application/json" \
     -d '{"message": "¿Qué reservas tengo?"}'
```

**La respuesta tarda**: la conexión se queda abierta hasta que el agente acaba, sin hacer nada más (no hay que
preguntar otra vez). En la GTX 1650:

- unos **15-40 s** por pregunta;
- la **primera** puede pasar de 2 minutos: Ollama carga el modelo en la GPU (arranque en frío). Las alertas no la
  cuentan para la latencia.

Mira lo que hizo el agente:

```bash
curl http://127.0.0.1:8200/sessions/s-001/trace -H "X-Client-Id: C-001"
```

Cada turno trae sus eventos ordenados: la API, el agente, cada llamada al modelo y cada consulta de text2sql, con
tiempos y tokens. Nunca el texto de la pregunta ni de la respuesta.

## 4. Las reglas, una a una

Con la API en marcha (simulada o real):

| Prueba | Comando | Qué tiene que salir |
|---|---|---|
| Sin cliente | `curl -X POST …/sessions/s-001/messages -H "Content-Type: application/json" -d '{"message":"hola"}'` | `401`, `missing_client` |
| Cliente que no existe (real) | igual con `-H "X-Client-Id: C-9999"` | `401`, `unknown_client` |
| Sesión de otro | `-H "X-Client-Id: C-002"` en la `s-001` de C-001 | `403`, `session_belongs_to_another_client` |
| Mensaje vacío | `-d '{"message":""}'` | `422` |
| Seguridad | `-d '{"message":"Hemos tenido un accidente y mi hijo está herido"}'` | `200`, `escalate_to_human: true`, `escalation_reason: "safety"`, el mensaje del 112, sin llamar al agente |
| Sesión que no existe | `curl …/sessions/s-404/trace -H "X-Client-Id: C-001"` | `404`, `session_not_found` |
| Dos mensajes a la vez | manda uno real y, mientras contesta, otro del mismo cliente | el segundo: `429`, `turn_in_progress` |

El límite de **50.000 tokens por cliente y día** (`429`, `daily_token_limit`) se cuenta en memoria: con unos 3.900
tokens por pregunta, son unas 13 preguntas. Si reinicias la API, vuelve a 0.

## 5. Dónde queda todo

- **Eventos** (lo que leen `/trace` y `/alerts`): `travel-agency/logs/<componente>/events-AAAA-MM-DD.jsonl`, una
  carpeta para la API, otra para el agente y otra para text2sql. Fuera de git.
- **Sesiones y tokens gastados**: en memoria. Al parar la API se pierden.

## 6. Tests y comprobaciones

```bash
make test                     # los tests de la API, con el agente simulado (no hace falta Ollama)
make check                    # ruff y ty
```

## Si algo falla

| Síntoma | Causa probable |
|---|---|
| `Address already in use` | Ya hay una API en el 8200: párala (Ctrl+C en su terminal) |
| `503` `ollama_unavailable` | Ollama no está arrancado, o `OLLAMA_BASE_URL` de `api/.env` no apunta a él |
| `502` `model_not_installed` | Falta `ollama pull qwen3:4b-instruct` |
| `504` `ollama_timeout` | El modelo no contestó a tiempo: mira `ollama ps` y la GPU |
| La respuesta tarda minutos | El arranque en frío de la primera pregunta; las siguientes van más rápido |
