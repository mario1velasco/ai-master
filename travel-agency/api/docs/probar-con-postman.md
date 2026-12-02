# Probar la API con Postman

Las mismas peticiones que [probar-con-make.md](probar-con-make.md), pero con clics y con comprobaciones automáticas
(cada petición dice en verde o en rojo si la respuesta es la esperada).

La API la levantas igual: desde `travel-agency/api/`, `make dev` (apartados 1 a 3 del tutorial de `make`). Postman
solo hace de cliente.

## 1. Importar (una vez)

En la carpeta [`postman/`](postman/) hay dos archivos:

| Archivo | Qué es |
|---|---|
| `travel-agency-api.postman_collection.json` | La **colección**: las peticiones, con sus comprobaciones |
| `travel-agency-local.postman_environment.json` | El **entorno**: la dirección de la API y los clientes de prueba |

En Postman: **Import** (arriba a la izquierda) → arrastra los dos archivos → **Import**.

Arriba a la derecha, en el desplegable de entornos, elige **Travel Agency local**. Sin él, `{{baseUrl}}` no se
sustituye y las peticiones fallan.

## 2. Las variables del entorno

| Variable | Valor | Para qué |
|---|---|---|
| `baseUrl` | `http://127.0.0.1:8200` | Dónde escucha `make dev` |
| `clientId` | `C-001` | El cliente que pregunta (va en la cabecera `X-Client-Id`) |
| `otherClientId` | `C-002` | Otro cliente, para probar que no puede usar la sesión del primero |
| `sessionId` | `s-001` | La conversación. Cámbiala para empezar otra |
| `lastTraceId` | (se rellena solo) | La traza de la última respuesta de «2. Mensaje» |

Para preguntar como otro cliente, cambia `clientId` (por ejemplo, `C-002`) y usa otro `sessionId`: una sesión es
siempre del cliente que la empezó.

## 3. En orden

| Petición | Qué hace | Qué tiene que salir |
|---|---|---|
| **1. Salud** | `GET /health` | `ollama: "mock"` con el agente simulado; `"ok"` con Ollama en marcha |
| **2. Mensaje** | Pregunta «¿Qué reservas tengo?» | La respuesta del agente. Con el real, tarda 15-40 s (la primera, más) |
| **3. Traza de la sesión** | `GET /sessions/s-001/trace` | Un turno por mensaje, con sus eventos |
| **4. Alertas de hoy** | `GET /alerts` | Normalmente `[]` |

La pestaña **Test Results** de cada respuesta dice si sus comprobaciones han pasado.

## 4. La carpeta «5. Reglas y errores»

Cada petición prueba una regla de la API. Lánzalas **después** de «2. Mensaje», que es la que crea la sesión:

| Petición | Lo que prueba |
|---|---|
| Seguridad | Un mensaje de peligro escala a una persona (`safety`) con el mensaje del 112, sin llamar al agente |
| Sin cabecera de cliente | `401 missing_client` |
| Cliente que no existe | `401 unknown_client`. **Solo con el agente real**: el simulado acepta cualquier cliente |
| Sesión de otro cliente | `C-002` pide la traza de la sesión de `C-001`: `403` |
| Mensaje vacío | `422` |
| Sesión que no existe | `404 session_not_found` |

## 5. Lanzarlas todas de una vez

Clic derecho en la colección → **Run collection** → **Run**. Postman las lanza en orden y enseña cuántas
comprobaciones pasan. Con el agente simulado todo debe salir en verde salvo «Cliente que no existe» (es la única que
necesita el agente real).

## Si algo falla

| Síntoma | Causa probable |
|---|---|
| `Could not send request` / `ECONNREFUSED` | La API no está en marcha: `make dev` en `travel-agency/api/` |
| `{{baseUrl}}` en rojo en la URL | No has elegido el entorno «Travel Agency local» |
| `403` en «2. Mensaje» | Esa sesión es de otro cliente: cambia `sessionId` |
| `429` `turn_in_progress` | Ya hay un mensaje tuyo en marcha: espera a su respuesta |
| `429` `daily_token_limit` | El cliente ha gastado sus 50.000 tokens de hoy: usa otro cliente o reinicia la API |
| `503` `ollama_unavailable` | Ollama no responde: `ollama ps` |
