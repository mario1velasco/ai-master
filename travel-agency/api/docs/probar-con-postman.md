# Probar la API con Postman

La colección de [`postman/`](postman/) es un **tutorial dentro de Postman**: la colección, cada carpeta y cada
petición tienen su explicación en la pestaña **Docs** (el icono del documento, en el panel de la derecha). Este archivo
solo cuenta cómo empezar; el resto está allí.

## 1. Arranca la API

En una terminal, y déjala abierta (Ctrl+C para pararla):

```bash
cd ~/ebis/travel-agency/api
make install            # solo la primera vez
cp .env.example .env    # solo la primera vez: las variables de Ollama
make dev                # http://127.0.0.1:8200
```

Antes de `make dev`, elige el modo en `api/config.yml`:

| Modo | `agent.use_mock` | Para qué |
|---|---|---|
| Simulado | `true` | Aprender la API sin Ollama: responde al instante y siempre «Respuesta simulada para C-001.» |
| Real | `false` (el de git) | Preguntar al agente de verdad. Ollama en marcha (`ollama ps`); 15-40 s por pregunta |

Si usas el simulado, vuelve a dejar `false` al acabar.

Para saber si está viva: http://127.0.0.1:8200/health en el navegador.

## 2. Importa la colección y el entorno (una vez)

**Import** (arriba a la izquierda) → arrastra los dos archivos de `postman/` → **Import**:

| Archivo | Qué es |
|---|---|
| `travel-agency-api.postman_collection.json` | Las peticiones, con su explicación y sus comprobaciones |
| `travel-agency-local.postman_environment.json` | Las variables: dirección de la API, cliente y sesión |

Después, en el desplegable de entornos (arriba a la derecha), elige **Travel Agency local**.

## 3. Sigue la colección en orden

Haz clic en el nombre de la colección y lee su **Docs**: es la explicación general. Después, carpeta a carpeta:

| Carpeta | Qué aprendes |
|---|---|
| **1. Empezar aquí** | Comprobar que la API y sus piezas (base y Ollama) están en marcha |
| **2. Conversación** | Enviar un mensaje como cliente, **escribir el tuyo** y ver qué pasó por dentro (la traza) |
| **3. Preguntas de ejemplo** | Preguntas reales que el agente sabe contestar, y otras que debe negarse a contestar |
| **4. Vigilancia** | Las alertas del día |
| **5. Reglas y errores** | Qué hace la API cuando algo no cuadra: peligro, sin cliente, sesión ajena, mensaje vacío… |

En cada petición: lee su **Docs**, pulsa **Send**, mira la respuesta y la pestaña **Test Results** (verde si la
respuesta es la esperada).

### Escribir tu propio mensaje

**2. Conversación → Enviar un mensaje** → pestaña **Body** → cambia el texto de `"message"` → **Send**.

### Otro cliente u otra conversación

Las variables del entorno (icono del ojo, arriba a la derecha → **Edit**):

| Variable | Valor | Para qué |
|---|---|---|
| `baseUrl` | `http://127.0.0.1:8200` | Dónde escucha `make dev` |
| `clientId` | `C-001` | Quién pregunta (cabecera `X-Client-Id`) |
| `otherClientId` | `C-002` | Otro cliente, para probar que no entra en la sesión del primero |
| `sessionId` | `s-001` | La conversación |
| `lastTraceId` | (se rellena solo) | El `trace_id` de la última respuesta |

Otro cliente → cambia `clientId` **y** `sessionId` (una sesión es del cliente que la empezó). Otra conversación →
solo `sessionId`.

## 4. Todas de una vez

Clic derecho en la colección → **Run collection** → **Run**. Con el agente **simulado**, todas en verde salvo
«Cliente que no existe» (esa la comprueba el agente real). Con el **real**, todas en verde, pero tarda varios minutos
y gasta unos 30.000 de los 50.000 tokens diarios de `C-001` (7 preguntas al agente, ~4.000 cada una).

## Si algo falla

La explicación general de la colección termina con una tabla de síntomas y soluciones. Las más habituales:

| Lo que ves | Qué hacer |
|---|---|
| `ECONNREFUSED` | La API no está en marcha: `make dev` |
| `{{baseUrl}}` en rojo | Elige el entorno «Travel Agency local» |
| `403` | La sesión es de otro cliente: cambia `sessionId` |
| `429 turn_in_progress` | Hay otro mensaje tuyo en marcha: espera su respuesta |
| `429 daily_token_limit` | Límite del día gastado: otro cliente, o reinicia la API |
| `503 ollama_unavailable` | Ollama no responde: `ollama ps` |
