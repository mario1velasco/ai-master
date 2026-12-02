<!-- diapositiva 1 -->

# Tema 11: Orquestación de agentes y workflows

Sesión 1 · Workflows multiservicio con n8n

---

<!-- diapositiva 2 -->

## Contenidos

- Automatizar procesos
- Niveles de autonomía
- n8n: puesta en marcha
- Arquitectura de n8n
- Tutorial Workflow n8n
- Robustez, agentes y límites
- Cierre y deberes

---

<!-- diapositiva 3 -->

# Automatizar procesos

---

<!-- diapositiva 4 -->

## Una tarea repetitiva, automatizada con un script

Ejemplo: copia de seguridad de una base de datos, cada noche a las 3:00

**cron** (cada noche a las 3:00) → **backup.sh** (un script) → **pg_dump** (volcado de la base de datos) → **Almacenamiento** (copia con fecha)

```bash
# crontab + backup.sh

# crontab: cada noche a las 3:00
0 3 * * * /opt/scripts/backup.sh

# backup.sh
pg_dump ventas > /tmp/ventas_$(date +%F).sql
cp /tmp/ventas_*.sql /mnt/copias/
```

- **Una herramienta:** la base de datos
- **Un paso:** siempre la misma secuencia
- **Determinista:** mismo resultado cada noche

> **Funciona bien cuando…**  
> La tarea es atómica y estable: una herramienta, un paso, sin decisiones → **un script es suficiente**

---

<!-- diapositiva 5 -->

## Cuando intervienen varias herramientas

Ejemplo: cada email con «factura» en el asunto → descargar el PDF → guardarlo en Drive → avisar

**Una herramienta**

```
0 3 * * *
backup.sh
Base de datos
```

Un script basta

**Varias herramientas: cada una con su API, sus credenciales y sus errores**

```python
# facturas.py
imap.login(usuario, clave)
pdf = adjunto(mensaje)
token = oauth_drive()
drive.subir(pdf, token)
slack.post(aviso)
# ¿y si falla? reintentar
# ¿cambió la API? reescribir
```

- **Email** · IMAP y su contraseña
- **PDF adjunto** · fichero binario
- **Google Drive** · API REST con OAuth 2.0
- **WhatsApp / Slack** · API y token propios

| Autenticación | Formatos | Errores y reintentos | Mantenimiento |
|---|---|---|---|
| una credencial por servicio | cada API devuelve datos distintos | cada servicio falla a su manera | código de integración que no deja de crecer |

**¿Y si esto ocurre 1.000 veces al día?**

---

<!-- diapositiva 6 -->

## ¿Qué es un workflow?

**Workflow**: pasos conectados que se ejecutan de forma automática a partir de un disparador.

| Disparador | Pasos | Datos | Decisiones | Gestión de errores |
|---|---|---|---|---|
| qué lo arranca | qué se hace | qué viaja | ramas | si algo falla |

**Ejemplo: facturas recibidas por email**

| Email con «factura» en el asunto | Descargar PDF, guardar en Drive, avisar | Email + PDF adjunto | ¿Trae PDF adjunto? | Drive falla: reintentar |
|---|---|---|---|---|

**Las 5 piezas están en cualquier herramienta**: n8n, Make, Airflow o código a medida.

---

<!-- diapositiva 7 -->

## Disparadores (1/5): manual

Manual · Programado · Webhook · Sondeo · Otro workflow

**Manual**: una persona lanza la ejecución cuando quiere

<!-- imagen: Persona (decide cuándo) → Ejecutar workflow (un clic = una ejecución) → Workflow -->

Ejecutar workflow · Workflow · Persona · decide cuándo · un clic = una ejecución

- **Uso típico:** Probar el workflow mientras se construye
- ✅ Control total: se ejecuta solo cuando alguien lo pide
- ⚠️ Depende de una persona: no sirve para automatizar

---

<!-- diapositiva 8 -->

## Disparadores (2/5): programado

Manual · Programado · Webhook · Sondeo · Otro workflow

**Programado (schedule)**: se lanza a una hora o con una frecuencia fija

**Planificador** (reloj del sistema) → cada día a las 8:00 (`0 8 * * *`, expresión cron) → **Workflow**

| Ejecuciones | lun 8:00 | mar 8:00 | mié 8:00 | jue 8:00 | vie 8:00 |
|---|---|---|---|---|---|

- **Uso típico:** Informes periódicos, copias de seguridad
- ✅ Predecible: se sabe cuándo se ejecuta
- ⚠️ No reacciona a lo que ocurre entre dos ejecuciones

---

<!-- diapositiva 9 -->

## Disparadores (3/5): webhook

Manual · Programado · Webhook · Sondeo · Otro workflow

**Webhook**: una URL que expone el workflow; el sistema de origen la llama cuando ocurre algo

**Sistema de origen** (pasarela de pagos) → evento: pago recibido, `POST https://…/webhook/pago` (*petición HTTP con los datos del evento*) → **Workflow** (expone la URL)

1. Ocurre el evento
2. Llama a la URL (push)
3. El workflow arranca

- **Uso típico:** Un pago recibido, un formulario enviado
- ✅ Inmediato (push): solo hay actividad cuando ocurre algo
- ⚠️ El sistema de origen debe ser capaz de emitir webhooks

---

<!-- diapositiva 10 -->

## Disparadores (4/5): sondeo (polling)

Manual · Programado · Webhook · Sondeo · Otro workflow

**Sondeo (polling)**: el workflow pregunta cada cierto tiempo «¿hay algo nuevo?»

**Workflow** (cada 5 min) → **Servidor de correo**:

- ¿hay algo nuevo? → no
- ¿hay algo nuevo? → no
- ¿hay algo nuevo? → 1 email

| | Sondeo | Webhook |
|---|---|---|
| **Inicia** | El workflow (pull) | El origen (push) |
| **Latencia** | Hasta el intervalo | Inmediata |
| **Requisito** | Ninguno | El origen emite webhooks |

- **Uso típico:** Buzón de correo, API sin webhooks
- ✅ Fácil de montar: no hace falta que el otro sistema colabore
- ⚠️ Introduce latencia; la mayoría de las consultas no devuelve nada

---

<!-- diapositiva 11 -->

## Disparadores (5/5): otro workflow

Manual · Programado · Webhook · Sondeo · Otro workflow

**Otro workflow**: un workflow llama a otro como si fuera un paso más (sub-workflow)

**Workflow A** · **Workflow B** → *envía datos y recibe el resultado* → **Sub-workflow** (arranca cuando lo llaman)

- **Uso típico:** Reutilizar un proceso desde varios workflows
- ✅ Una sola versión que mantener; se prueba por separado
- ⚠️ Más workflows que seguir al depurar

---

<!-- diapositiva 12 -->

## ¿Qué es orquestar?

El **orquestador** no ejecuta las tareas: **coordina** los servicios que las ejecutan.

**Orquestar es decidir:**

- **Qué** se ejecuta
- **En qué orden**
- **Con qué dependencias**
- **Qué pasa si falla**
- **Cómo se vigila**

**Orquestador** (decide qué se ejecuta y cuándo) → **Definición del workflow** (pasos, orden y dependencias) → Email · LLM · Base de datos · Slack

*Servicios: cada uno ejecuta su tarea*

**Orquestador + definición = workflow en ejecución**

---

<!-- diapositiva 13 -->

## ¿Qué es iPaaS? (1/2)

**iPaaS** (*Integration Platform as a Service*): plataforma de **integración entre sistemas**

- Conecta **aplicaciones SaaS, bases de datos y sistemas internos**
- Usa **conectores ya construidos**: no se desarrolla cada integración desde cero

**Sin iPaaS: integraciones punto a punto**

<!-- imagen: CRM, ERP, hojas de cálculo, base de datos y email conectados todos con todos -->

CRM · ERP · Hojas de cálculo · Base de datos · Email

Una integración a medida por cada par de sistemas: con 5 sistemas, hasta **10 conexiones**.

**Con iPaaS: una plataforma central**

<!-- imagen: CRM, ERP, hojas de cálculo, base de datos y email conectados a una plataforma iPaaS central -->

CRM · ERP · Hojas de cálculo · Base de datos · Email → Plataforma iPaaS

Cada sistema se conecta una sola vez: **5 conexiones**. Un sistema nuevo, una conexión más.

---

<!-- diapositiva 14 -->

## ¿Qué es iPaaS? (2/2): componentes y plataformas

**Componentes comunes**

| Conectores | Disparadores | Transformación | Lógica | Ejecución | Monitorización |
|---|---|---|---|---|---|
| Integraciones con autenticación | Eventos y horarios | Mapear campos entre formatos | Condiciones, bucles y ramas | Gestionada: reintentos y colas | Historial de ejecuciones |

**Tres plataformas, un rasgo distintivo**

| Zapier | Make | n8n |
|---|---|---|
| **La más sencilla** | **Lógica visual más rica** | **Abierta y con IA** |
| 7.000+ apps conectadas | Escenarios visuales | Fair-code y autoalojable |
| No-code: lista en minutos | Ramas, bucles y filtros | Código cuando hace falta |
| Solo SaaS | Solo SaaS | Nodos de IA y agentes |
| Pago por tarea | Pago por operación | Pago o autoalojable |

---

<!-- diapositiva 15 -->

## Antes y después de los LLMs

| 2010 | 2011 | 2016 | 2019 | 2023 en adelante |
|---|---|---|---|---|
| IFTTT | Zapier | Integromat, hoy Make | n8n | nodos de IA y agentes |

**Antes** · Conectores con reglas fijas

Aplicaciones de origen → Reglas fijas → Aplicaciones de destino

Lo no estructurado queda fuera: **lo interpreta una persona**

**Después** · Los mismos conectores, con un LLM en medio

Aplicaciones de origen → LLM: interpreta → Aplicaciones de destino

Lo no estructurado entra en el flujo: **la persona supervisa**

| | | |
|---|---|---|
| Datos estructurados → **También texto, audio, PDF e imágenes** | Reglas fijas → **Decisiones semánticas** | La persona interpreta → **La persona supervisa** |

**Los LLMs no sustituyen a los conectores: los aprovechan**

---

<!-- diapositiva 16 -->

## La misma tarea, cuatro formas de automatizarla

Ejemplo: cada email con «factura» en el asunto → descargar el PDF → guardarlo en Drive → avisar

| Script + cron | Low-code | Workflow + LLM | Agente |
|---|---|---|---|
| cada hora → facturas.py | Email → PDF → Drive → Aviso | Email → PDF → Drive → Aviso | Objetivo → Agente |
| `for m in facturas(): drive.subir(m.pdf) avisar(m)` | Zapier · Make · n8n | LLM · ¿es una factura? | |
| **Solo para quien sabe programar** | **Bloques visuales, reglas fijas** | **El LLM interpreta; el camino sigue fijo** | **Recibe un objetivo y decide los pasos** |
| desde hace décadas | ~2011 en adelante | ~2023 | ~2024 en adelante |

**Más autonomía, menos reglas escritas a mano**

---

<!-- diapositiva 17 -->

## La tarea, resuelta por un agente

**Objetivo:** «Archiva las facturas del mes en Drive» — el agente decide cada paso **en bucle**

**Arnés (harness):** ejecuta el bucle y gestiona las herramientas — *repite hasta cumplir el objetivo*

**Objetivo** (una frase, sin pasos escritos) → 1 · **Planificar** (¿qué paso toca?) → **LLM** → 2 · **Actuar** (descarga y guarda) → 3 · **Observar** (¿quedan facturas?) → **Resultado** (Facturas archivadas y resumen)

**Tools** (herramientas / servidores MCP): Email (MCP) · Google Drive (MCP) · Base de datos (MCP) · Terminal (tool) · Web (tool)

**El LLM propone el siguiente paso; el arnés organiza el trabajo**

---

<!-- diapositiva 18 -->

## El agente diseña el workflow

**Workflow diseñado por una persona**

**Persona** (define cada paso): Email nuevo → ¿Asunto contiene «factura»? → Descargar adjunto → Guardar en Drive → Avisar

*se dibuja antes de ejecutar*

**Workflow generado por un agente**

**Objetivo** «Archiva las facturas del mes» → **Agente** (planifica y ejecuta):

1. Buscar emails con facturas
2. Descargar los PDF
3. Copiar a la carpeta de Drive
4. Comprobar y resumir

*se genera mientras se ejecuta*

**El workflow ya no solo se dibuja: el agente lo planifica y lo ejecuta**

---

<!-- diapositiva 19 -->

## ¿Por qué seguir usando iPaaS? (1/2)

**Workflows inteligentes:** un esqueleto **determinista** con pasos de **LLM o agente** acotados por **guardrails**

**70 %** · **El proceso se conoce de antemano** · pasos deterministas del workflow

Disparadores → Reglas → Conectores → Reintentos

Siempre el mismo camino

**30 %** · **Abierto o ambiguo** · paso de LLM o agente

**Guardrails**

- Validación
- Esquema JSON
- Aprobación humana

n8n, Zapier y Make **ya incluyen agentes**: en n8n, el nodo **AI Agent** es un paso más del workflow

---

<!-- diapositiva 20 -->

## ¿Por qué seguir usando iPaaS? (2/2): ejemplo

**Ejemplo:** una clínica de fisioterapia y cuatro de sus workflows

| Citas y recordatorios | Facturación y cobros | Clasificar mensajes de pacientes | Resumen de la sesión para la historia |
|---|---|---|---|
| Determinista | Determinista | LLM | LLM + revisión humana |

**Qué aporta el esqueleto determinista**

| Determinismo | Costes predecibles | Menos alucinaciones | Trazabilidad |
|---|---|---|---|
| Mismo camino siempre | El LLM, solo donde aporta | Menos pasos abiertos | Cada paso, registrado |

---

<!-- diapositiva 21 -->

# Niveles de autonomía

---

<!-- diapositiva 22 -->

## El espectro de autonomía

| | | Qué decide el LLM |
|---|---|---|
| 0 · Nivel 0 | Automatización basada en reglas | No decide nada |
| 1 · Nivel 1 | Workflow aumentado con IA | Interpreta datos |
| 2 · Nivel 2 | Enrutamiento semántico | Elige la rama |
| 3 · Nivel 3 | Agente acotado dentro del workflow | Elige las herramientas |
| 4 · Nivel 4 | Agente orquestador | Decide el plan completo |

*Más predecibilidad, menor coste y depuración más sencilla* ⟷ *Más flexibilidad*

La mayoría de automatizaciones útiles hoy están en los **niveles 1 a 3**. Criterio de diseño: elegir el **nivel más bajo** que resuelva el problema.

---

<!-- diapositiva 23 -->

## Nivel 0 · Automatización basada en reglas

> **Qué decide el LLM:** nada. El camino y cada decisión están escritos de antemano.

**Ejemplo:** alta de un lead comercial

| Formulario web | Google Sheets | Slack |
|---|---|---|
| nuevo lead | se añade una fila | aviso al equipo comercial |

El camino y cada decisión son reglas escritas de antemano por el diseñador. **Ningún paso llama a un LLM.**

**Cuándo usarlo**  
Datos estructurados y reglas claras. Es el nivel más barato, rápido y predecible.

**Límite**  
No puede interpretar texto libre ni casos que no se hayan previsto.

---

<!-- diapositiva 24 -->

## Nivel 1 · Workflow aumentado con IA

> **Qué decide el LLM:** nada del camino. Solo interpreta datos no estructurados: extrae, resume, traduce o transcribe.

**Ejemplo 1:** contrato en PDF

Contrato en PDF → LLM: extrae → <!-- original: segundo_lector.txt -->JSON con los campos<!-- /original -->

**Ejemplo 2:** llamada comercial

Grabación → LLM: transcribe → LLM: resume → CRM

**Cuándo usarlo**  
El proceso es fijo pero la entrada es texto, audio o documentos.

**Riesgo**

- El LLM puede **inventar o equivocarse** al extraer
- Mitigación: **esquema JSON** y **validación** posterior

---

<!-- diapositiva 25 -->

## Nivel 2 · Enrutamiento semántico

> **Qué decide el LLM:** qué rama seguir, entre opciones que define el diseñador.

**Ejemplo:** clasificación de emails de soporte

Email de soporte → LLM: clasifica → Facturación · Incidencia técnica · Urgente

*Las ramas las define el diseñador; el LLM solo elige una.*

**Cuándo usarlo**  
Hay que decidir según el significado del contenido, no según un campo concreto.

**Ventaja**  
Las rutas posibles siguen acotadas y son auditables.

**Riesgo**  
Categorías mal definidas o solapadas.

---

<!-- diapositiva 26 -->

## Nivel 3 · Agente acotado dentro del workflow

> **Qué decide el LLM:** qué herramientas usar, en qué orden y cuántas veces, dentro de un paso concreto del workflow. El resto del workflow sigue siendo fijo.

**Ejemplo:** «Valida el alta de este proveedor; si faltan datos, búscalos en la base de datos o en el registro mercantil»

Alta de proveedor → AI Agent: valida → Guardar

Herramienta: base de datos · Herramienta: registro mercantil

| | Workflow | Agente |
|---|---|---|
| **Quién decide el camino** | El diseñador | El LLM |
| **Predecible** | Sí | No del todo |
| **Coste por ejecución** | Bajo y conocido | Variable |
| **Depuración** | Sencilla | Más difícil |

**Cómo acotarlo**

- Herramientas limitadas y máximo de iteraciones
- Salida estructurada y aprobación humana

**«Si puedes dibujar el diagrama, probablemente necesitas un workflow. Si no puedes, quizá un agente»**

---

<!-- diapositiva 27 -->

## Nivel 4 · Agente orquestador

> **Qué decide el LLM:** el plan completo. Qué pasos hay, en qué orden, con qué dependencias y a qué otros agentes delegarlos.

**Ejemplo:** Claude Code con un agente planificador

**Agente planificador** «añadir exportación a CSV con tests» → Agente trabajador (tarea 1) · Agente trabajador (tarea 2) · Agente trabajador (tarea 3)

*El planificador divide el encargo en tareas y las reparte; herramientas como Orca coordinan varios agentes en paralelo.*

**Cuándo usarlo**  
Tareas abiertas y largas donde el camino no se conoce de antemano.

**Riesgos**

- **Coste y latencia** altos; resultados variables
- Requiere **verificación automática** (tests) y **aprobación humana**

---

<!-- diapositiva 28 -->

# n8n: puesta en marcha

---

<!-- diapositiva 29 -->

## ¿Qué es n8n?

Plataforma **visual** de automatización de workflows, ampliable con **código** (JavaScript / Python).

- **Licencia fair-code**: código visible, uso interno gratuito, autoalojable.
- **Cientos de integraciones** listas para usar.
- **Nodos de IA nativos**: LLMs, agentes, RAG.
- **Versión cloud o en tu propio servidor**: los datos no salen de casa.

<!-- imagen: canvas de n8n con tres nodos ejecutados -->

*El canvas de n8n: un workflow de tres nodos ya ejecutado*

---

<!-- diapositiva 30 -->

## n8n frente a otras herramientas

| Herramienta | Tipo | Autoalojable | Enfoque |
|---|---|---|---|
| Zapier | SaaS no-code | No | Usuario de negocio, integraciones sencillas |
| Make | SaaS low-code | No | Escenarios visuales más complejos |
| **n8n** | Fair-code | **Sí** | **Técnico + IA, autoalojado** |
| Activepieces | Open source | Sí | Alternativa open source a Zapier |
| Windmill / Kestra | Open source | Sí | Código o YAML primero |

**«Elegimos n8n porque es el estándar de facto en automatización con IA y se puede montar gratis en local»**

---

<!-- diapositiva 31 -->

## Puesta en marcha con Docker Compose (1/2)

En un `docker-compose.yml` definimos los **cuatro servicios** de la clase

| Servicio | Puerto | Función |
|---|---|---|
| n8n | 5678 | Editor y motor de workflows |
| postgres | 5432 | Base de datos de facturas |
| mailpit | 8025 web · 1025 SMTP | **Bandeja de entrada falsa para pruebas**: recibe los emails del workflow sin enviarlos a nadie |
| api | 8000 | API de ejemplo (FastAPI) |

```yaml
# docker-compose.yml
services:
  n8n:
    image: docker.n8n.io/n8nio/n8n
    ports: ["5678:5678"]
    volumes: [n8n_data:/home/node/.n8n, …]
    depends_on: [postgres, mailpit, api]
  postgres:
    image: postgres:16
    ports: ["5432:5432"]
    environment: …
    volumes: [pg_data:/var/lib/postgresql/data, …]
  mailpit:
    image: axllent/mailpit
    ports: ["8025:8025", "1025:1025"]
  api:
    build: ../ebis-facturas
    ports: ["8000:8000"]
volumes: …
```

**Recordatorio**: Docker empaqueta la aplicación con todo lo que necesita; **Docker Compose** levanta varios servicios a la vez.

---

<!-- diapositiva 32 -->

## Puesta en marcha con Docker Compose (2/2)

Todo en la carpeta `ebis-n8n`: **un comando** levanta los cuatro servicios

```
# CARPETAS
ebis-t11/
└─ ebis-sesion-1/
   ├─ ebis-facturas/         # API de ejemplo
   └─ ebis-n8n/
      ├─ docker-compose.yml
      ├─ init/               # tabla SQL
      ├─ workflows/
      └─ scripts/
```

```bash
# TERMINAL · ebis-n8n
docker compose up -d --build     # arrancar
docker compose down              # parar
```

| n8n | Mailpit | API |
|---|---|---|
| localhost:5678 | localhost:8025 | localhost:8000/docs |

**¿Por qué desde n8n se usa `postgres:5432` y no `localhost`?**

- En la red de Compose, cada servicio se llama **por su nombre**
- `localhost` dentro de un contenedor es el propio contenedor

**Red de Compose:** n8n → `postgres:5432` · `mailpit:1025` · `api:8000`

---

<!-- diapositiva 33 -->

## Primer arranque (1/3): crear la cuenta de propietario

**Lo primero que pide n8n**

- En el primer acceso, n8n pide crear el **usuario propietario** (administrador).
- La contraseña necesita **8+ caracteres, un número y una mayúscula**.
- Esta cuenta **vive en tu instancia**, no en la nube de n8n.

<!-- imagen: formulario «Set up owner account», vacío y rellenado -->

*1 · Formulario «Set up owner account»* · *2 · Datos rellenados → Next*

---

<!-- diapositiva 34 -->

## Primer arranque (2/3): la pantalla de inicio

<!-- imagen: pantalla Overview de n8n con sus partes numeradas -->

1. **Barra lateral**: crear, buscar, Overview
2. **Abajo**: plantillas, insights, ajustes
3. **Lista de workflows**
4. Pestañas **Credentials** y **Executions**
5. Botón **Create workflow**

**Asistente de IA**: aparece la primera vez; se configura después.

*Pantalla **Overview**: lo que se ve al entrar en n8n*

---

<!-- diapositiva 35 -->

## Primer arranque (3/3): nuestro primer workflow

1. **Canvas vacío**: n8n invita a añadir el primer paso.
2. **Panel de triggers**: «What triggers this workflow?»

<!-- imagen: canvas vacío con «Add first step» y el panel de triggers -->

Todo workflow empieza **eligiendo su disparador**.

---

<!-- diapositiva 36 -->

## Tour del editor

<!-- imagen: editor de n8n con el workflow «Hola workflow» y sus partes numeradas -->

1. **Canvas**: donde se dibuja el workflow
2. **Panel de nodos (+)**: buscar y añadir nodos
3. Botón **«Execute workflow»**: lanzar una prueba
4. Pestaña **Executions**: historial
5. **Save / Publish**: guardar y poner en marcha
6. **Menú**: credenciales, plantillas, variables

*El editor de n8n 2.49 con el workflow «Hola workflow» abierto*

---

<!-- diapositiva 37 -->

# Arquitectura de n8n

---

<!-- diapositiva 38 -->

## El nodo: la pieza básica

**Un nodo = un paso.** Hay cuatro grandes tipos:

| Trigger | Acción | Lógica / core | IA |
|---|---|---|---|
| **Arranca el workflow.** Webhook, Schedule, Gmail… | **Hace algo en un servicio.** Postgres, Slack, HTTP Request… | **Decide o transforma.** IF, Switch, Merge, Edit Fields, Code | **Usa un modelo.** LLMs, clasificadores, extractores, agentes |

**Un workflow mínimo:**

Trigger → Acción → IF → Rama **true** / Rama **false**

---

<!-- diapositiva 39 -->

## El panel de un nodo (NDV)

| INPUT | Parámetros | OUTPUT |
|---|---|---|
| lo que llega | configuración | lo que sale |

<!-- imagen: panel de un nodo HTTP Request con INPUT, parámetros y OUTPUT -->

**«Siempre puedes ver qué entra y qué sale de cada nodo: es la principal herramienta de depuración»**

---

<!-- diapositiva 40 -->

## Cómo viajan los datos: items

> **Regla:** un nodo se ejecuta **una vez por cada item** que recibe

**Entrada: una lista de 3 items**

```json
// JSON · 3 items (uno por factura)
[
  { "json": { "proveedor": "Acme",  "importe": 120.5 } },
  { "json": { "proveedor": "Beta",  "importe": 89.0 } },
  { "json": { "proveedor": "Gamma", "importe": 45.0 } }
]
```

**Nodo:** Enviar email (se ejecuta 3 veces) → **Salida: 3 emails**: Email a Acme · Email a Beta · Email a Gamma

- Cada item tiene **json** (datos) y **binary** (ficheros: PDF, imagen)
- `$json` = el json del item que se está procesando

¿**Un solo email** con todas las facturas?  
Agrupa antes los items en uno (nodo **Aggregate**)

---

<!-- diapositiva 41 -->

## 100 eventos: ¿de golpe o uno a uno?

**Webhook** · una ejecución por petición

- 100 peticiones → **100 ejecuciones** independientes
- Corren **en paralelo** (modo normal: sin límite por defecto)
- **Queue mode** (Redis + workers): cada worker, 10 a la vez (`--concurrency=N`)

Así se ve en Executions:

```
Ejecución #1043 ·   1 item
Ejecución #1044 ·   1 item
Ejecución #1045 ·   1 item
… y 97 filas más: 100 ejecuciones
```

**Sondeo** · una ejecución con N items

- 100 emails nuevos → **1 ejecución con 100 items**
- Cada nodo procesa los 100 items y luego pasa al siguiente
- Un item que falla **detiene el nodo entero** (salvo **On Error → Continue**)

Así se ve en Executions:

```
Ejecución #57 ·   100 items
item 1 | item 2 | item 3 | … item 100
Los 100 items pasan juntos por cada nodo
```

> ⚠️ **Mucho volumen a la vez** = llamadas al LLM en paralelo → **límites de la API** (error 429 de OpenAI)

---

<!-- diapositiva 42 -->

## Cómo limitarlo: tres ajustes en n8n

**Concurrencia global**  
**Dónde:** docker-compose.yml, servicio n8n

```yaml
# docker-compose.yml
# dentro del servicio n8n
environment:
  N8N_CONCURRENCY_PRODUCTION_LIMIT: "5"
```

```bash
# Terminal · aplica el cambio
$ docker compose up -d
```

**Máx. 5 ejecuciones** de producción a la vez; el resto, en cola  
Se aplica al **reiniciar** el contenedor

**Lotes con pausa**  
**Dónde:** en el canvas del workflow

**Loop Over Items** · 10 → Nodo LLM → **Wait** · 2 s

**Lotes de 10** con **2 s** de pausa: las llamadas se reparten en el tiempo  
En HTTP Request: Options › **Batching**

**Reintentos**  
**Dónde:** nodo del LLM › pestaña Settings

**OpenAI · Message a model** (Parameters · **Settings**)

| Retry On Fail | ✓ |
|---|---|
| Max. Tries | 3 |
| Wait Between Tries (ms) | 2000 |

Si llega un **429**, el nodo espera y reintenta, hasta **3 intentos**  
Se activa en cada nodo, no en el workflow

---

<!-- diapositiva 43 -->

## Expresiones: usar datos de pasos anteriores

Sintaxis `{{ … }}` dentro de cualquier parámetro: lo que va entre llaves se calcula con los datos de la ejecución.

| Expresión | Qué devuelve |
|---|---|
| `{{ $json.importe }}` | Campo del item actual |
| `{{ $json.importe * 1.21 }}` | Con cálculo |
| `{{ $('Webhook').item.json.body.email }}` | Dato de un nodo anterior concreto |
| `{{ $now.toFormat('yyyy-MM-dd') }}` | Fecha actual |

<!-- imagen: campo total_con_iva con la expresión {{ $json.importe * 1.21 }} y su resultado, 1210 -->

*n8n muestra el <!-- original: segundo_lector.txt -->**resultado** bajo<!-- /original --> la expresión*

> **Tip:** arrastrar un campo del panel INPUT al parámetro crea la expresión automáticamente.

---

<!-- diapositiva 44 -->

## El catálogo de nodos de n8n

| Categoría | Para qué sirve |
|---|---|
| **AI** | LLMs y agentes |
| **Action in an app** | Cientos de integraciones: Gmail, Slack, Postgres, Google Sheets… |
| **Data transformation** | Cambiar la forma de los datos |
| **Flow** | Decidir y ramificar |
| **Core** | HTTP, código, webhooks, sub-workflows |
| **Human review** | Pedir aprobación a una persona y esperar |

<!-- imagen: panel de nodos «What happens next?» -->

*Panel de nodos: «What happens next?»*

---

<!-- diapositiva 45 -->

## Componentes (1/5): Triggers

<!-- imagen: ocho triggers de ejemplo en un canvas de n8n -->

*Ocho triggers de ejemplo en un canvas de n8n*

El **rayo** a la izquierda del nodo indica que es un **trigger**: el punto por el que arranca el workflow.

- **Manual Trigger**: probar
- **Schedule Trigger**: cada día a las 8:00
- **Webhook**: otro sistema llama a una URL
- **On form submission**: formulario web generado por n8n
- **On chat message**: chat para agentes
- **App trigger**: p. ej. nuevo email en Gmail
- **Error Trigger**: cuando falla otro workflow
- **When executed by another workflow**: sub-workflows

---

<!-- diapositiva 46 -->

## Componentes (2/5): acciones en aplicaciones y HTTP Request

- Cada **integración** ofrece **operaciones**: insertar, buscar, actualizar…
- Si una app no tiene nodo, **HTTP Request** habla con cualquier **API REST**.

<!-- imagen: nodo HTTP Request con sus parámetros y la respuesta de una API de tipos de cambio; panel de nodos con las acciones de Postgres -->

*Nodo **HTTP Request**: parámetros a la izquierda, respuesta de la API a la derecha*

Buscar **Postgres** en el panel de nodos muestra sus **6 <!-- original: segundo_lector.txt -->acciones** y<!-- /original -->** su trigger.

---

<!-- diapositiva 47 -->

## Componentes (3/5): transformar datos

<!-- imagen: workflow con Facturas de ejemplo → Edit Fields → Filter → Sort → Aggregate, y el panel de Edit Fields -->

- **Edit Fields (Set)**: crear o renombrar campos
- **Filter**: quitar items que no cumplen una condición
- **Sort / Limit**: ordenar y quedarse con los primeros
- **Aggregate**: juntar items en uno
- **Split Out**: separar una lista en items
- **Date & Time**: operar con fechas
- **Code**: JavaScript o Python cuando no hay nodo

*Edit Fields: un campo por fila*

---

<!-- diapositiva 48 -->

## Componentes (4/5): controlar el flujo

<!-- imagen: workflow con Loop Over Items, Switch, IF y Merge, y la condición de un nodo IF -->

- **IF**: dos caminos
- **Switch**: varios caminos
- **Merge**: juntar ramas
- **Loop Over Items**: procesar por lotes
- **Wait**: esperar un tiempo o un evento
- **Stop and Error**: detener el workflow con un error

*Loop Over Items, Switch, IF y Merge en un mismo workflow*

*Condición del nodo IF*

---

<!-- diapositiva 49 -->

## Componentes (5/5): utilidades del núcleo

- **Execute Workflow**  
  Llamar a otro workflow.
- **Respond to Webhook**  
  Contestar al que llamó.
- **Send and Wait for approval**  
  Human in the loop: esperar una aprobación.
- **Sticky Note**  
  Documentar el workflow en el propio canvas.

<!-- imagen: Webhook → Execute Workflow → Send and Wait → Respond to Webhook, con un Sticky Note -->

*Webhook → Execute Workflow → Send and Wait → Respond to Webhook, con un Sticky Note*

Son las piezas que **conectan workflows entre sí**, con el sistema que llama y con las personas.

---

<!-- diapositiva 50 -->

## Cada nivel de autonomía, en n8n

Qué nodos de n8n se usan en cada nivel del espectro de autonomía

| | |
|---|---|
| **Nivel 0** · Automatización basada en reglas | Triggers · IF · Switch · Edit Fields · Nodos de aplicaciones |
| **Nivel 1** · Workflow aumentado con IA | Information Extractor · Basic LLM Chain · Summarization |
| **Nivel 2** · Enrutamiento semántico | Text Classifier · Sentiment Analysis · LLM + Switch |
| **Nivel 3** · Agente acotado dentro del workflow | AI Agent · Herramientas (Tools) · Structured Output Parser · Max Iterations |
| **Nivel 4** · Agente orquestador | AI Agent · AI Agent Tool |

---

<!-- diapositiva 51 -->

## Credenciales

- Se guardan **cifradas una sola vez** y se **reutilizan en todos los nodos**.
- Sirven para API keys, OAuth y usuario / contraseña de base de datos.
- **Nunca** se escriben dentro del nodo ni de una expresión.

> El nodo guarda solo una **referencia**: el workflow se exporta sin exponer las claves.

<!-- imagen: pestaña Credentials con OpenAI, SMTP Mailpit y Postgres EBIS; credencial de Postgres con la conexión probada -->

*Pestaña **Credentials**: una credencial por servicio*

*Credencial de Postgres: conexión probada*

---

<!-- diapositiva 52 -->

## Ejecuciones: probar vs producción

**Manual vs producción**

- **Ejecución manual** (botón «Execute»): para probar paso a paso.
- **Ejecución de producción**: el workflow está publicado y lo dispara su trigger.

**Webhook: dos URL**

- **Test URL**: solo escucha mientras pruebas.
- **Production URL**: activa cuando el workflow está publicado.

**n8n 2.x: Save y Publish**

- **Save** guarda cambios sin tocar lo que está en producción.
- **Publish** los pone en marcha.

**Pestaña Executions**

- Historial de cada ejecución con sus datos.
- Es donde se mira qué pasó cuando algo falla.

<!-- imagen: pestaña Executions con ejecuciones correctas y con error -->

*Pestaña **Executions**: historial con el estado de cada ejecución*

**Pin data**  
Fijar la salida de un nodo para seguir probando sin volver a ejecutarlo ni llamar al LLM.  
En el editor se ve como un banner morado.

---

<!-- diapositiva 53 -->

## Ejemplo 1: «Hola, workflow»

> **Enunciado**  
> *«Workflow manual que consulta una API pública, se queda con los campos que nos interesan y los formatea»*

| 01 · **Manual Trigger** | 02 · **HTTP Request** | 03 · **Edit Fields** | 04 · **Ejecutar** |
|---|---|---|---|
| El workflow arranca al pulsar el botón. | GET a una API pública, p. ej. tipos de cambio. | Quedarse con 2-3 campos y crear uno calculado con una expresión. | Ver los items en cada nodo. |

<!-- imagen: canvas con When clicking 'Execute workflow' → Consultar tipos de cambio → Preparar datos -->

---

<!-- diapositiva 54 -->

# Tutorial Workflow n8n

---

<!-- diapositiva 55 -->

## Qué vamos a construir

**Un proceso de negocio completo, nodo a nodo en n8n**

**Webhook** (POST /facturas) → **Extraer datos** (IA) → **Validar** (IF) → **Clasificar** (Switch: OK · revisar · rechazar) → **Postgres** (insertar) → **Email** (notificar) → **Respond to Webhook** (respuesta)

**Entorno**

`docker-compose`: **n8n** (el editor y el motor) · **Postgres** (la tabla de facturas) · **Mailpit** (correo de pruebas)

**Proveedor de LLM** (API key de OpenAI, Anthropic u OpenRouter)

---

<!-- diapositiva 56 -->

## 01 · El disparador: Webhook

Nodo **Webhook**, método `POST`, ruta `/facturas`. Probar con Postman o curl enviando el texto de una factura:

```bash
curl -X POST http://localhost:5678/webhook-test/facturas \
  -H "Content-Type: application/json" \
  -d '{"texto": "FACTURA 2026-001 · Acme S.L. · CIF B12345678 · Total 1.210,00 €"}'
```

<!-- imagen: nodo Webhook con la Test URL y el OUTPUT con la petición en JSON -->

1. **Parámetros**: Test URL, método `POST` y ruta `facturas`.
2. **OUTPUT**: la petición recibida, en JSON.

> **Qué mirar en el OUTPUT**  
> El texto de la factura llega dentro de `body.texto`: es lo que usará el siguiente nodo.

---

<!-- diapositiva 57 -->

## 02-03 · Extraer datos con IA (1/2)

- Nodo de IA de extracción (**Information Extractor** o **Basic LLM Chain** con salida estructurada) conectado a un **Chat Model**.
- Esquema de salida: `numero`, `proveedor`, `cif`, `fecha`, `base`, `iva`, `total`.

**Texto libre**

*FACTURA 2026-001 · Acme S.L. · CIF B12345678 · Fecha 12/01/2026 · Base 1.000,00 € · IVA 210,00 € · Total 1.210,00 €*

→ **LLM** + esquema →

```json
// JSON con campos fijos
{ "numero": "2026-001",
  "proveedor": "Acme S.L.",
  "cif": "B12345678",
  "fecha": "2026-01-12",
  "base": 1000.00,
  "iva": 210.00,
  "total": 1210.00 }
```

**Sin esquema** · *«…el total asciende a 1.210 euros…»*  
El siguiente nodo no sabe dónde está el total

**Con esquema** · mismos campos y tipos en cada ejecución  
`{{ $json.total }}` funciona en todas las ejecuciones

**«El LLM no decide el camino: solo convierte texto en datos estructurados (nivel 1)»**

---

<!-- diapositiva 58 -->

## 02-03 · Extraer datos con IA (2/2): el nodo en n8n

| Texto libre | LLM + esquema | JSON con campos fijos |
|---|---|---|
| INPUT: body.texto | un atributo por campo | OUTPUT |

<!-- imagen: nodo Extraer datos (IA) con el INPUT, los atributos y el OUTPUT fijado -->

*El banner morado indica que la salida está **fijada (pin data)**: se reutiliza sin volver a llamar al LLM.*

---

<!-- diapositiva 59 -->

## 04 · Validar: nodo IF

**Reglas**

- `total > 0`
- `cif no vacío`
- `base + iva ≈ total`

**IF** → **true**: la factura continúa · **false**: se marca «rechazar»

<!-- imagen: condiciones del nodo Validar y su OUTPUT por la rama true -->

*Condiciones del nodo «Validar», unidas con **AND***

**OUTPUT**: la factura sale por la **True Branch** porque cumple las reglas.

> Las reglas que se pueden escribir **no necesitan IA**: son gratis, rápidas y siempre dan el mismo resultado.

---

<!-- diapositiva 60 -->

## 05 · Clasificar: Switch o clasificador con IA

**Opción A · determinista**

Nodo **Switch** por importe:

- menos de 1.000 € → **OK**
- 1.000 € o más → **revisar**

**Opción B · con IA**

Nodo **Text Classifier** con las categorías **OK / revisar / rechazar** y una descripción de cada una.

| | Reglas (Switch) | IA (Text Classifier) |
|---|---|---|
| **Coste** | Ninguno: no llama al LLM | Una llamada al LLM por factura |
| **Explicabilidad** | Total: la regla está escrita | Menor: conviene pedir también el motivo |
| **Casos ambiguos** | Solo cubre lo que tenga regla | Los resuelve mejor: interpreta el texto |
| <!-- original: segundo_lector.txt -->**Cuándo usarlo**<!-- /original --> | El criterio se puede escribir | El criterio depende del significado |

<!-- imagen: reglas del nodo Switch, con las salidas OK y revisar -->

*Opción A: reglas del **Switch***

---

<!-- diapositiva 61 -->

## 06 · Guardar: Postgres

- Nodo **Postgres** → **Insert** en la tabla `facturas`, mapeando campos con expresiones.
- Usa la **credencial de Postgres** guardada en n8n.

> **Tip:** usar **«Insert or Update»** (upsert) por número de factura para no duplicar si se relanza.

| Columna | Valor (expresión) |
|---|---|
| numero | `{{ $json.output.numero }}` |
| proveedor | `{{ $json.output.proveedor }}` |
| cif | `{{ $json.output.cif }}` |
| total | `{{ $json.output.total }}` |
| estado | `{{ $json.estado }}` |

*Tabla `facturas`: una columna por campo extraído, más el estado*

<!-- imagen: nodo «Guardar factura» de Postgres -->

*Nodo «Guardar factura»*

---

<!-- diapositiva 62 -->

## 07 · Notificar: email

Nodo **Send Email** vía SMTP de **Mailpit**. Asunto y cuerpo se escriben con expresiones:

```
# ASUNTO DEL EMAIL
Factura {{ $json.numero }} de {{ $json.proveedor }}: {{ $json.estado }}
```

<!-- imagen: nodo Send Email con la credencial SMTP Mailpit y la bandeja de Mailpit con los avisos -->

**Mailpit**: servidor de correo de pruebas; recibe los emails del workflow para verlos en el navegador.

---

<!-- diapositiva 63 -->

## 08 · Responder al sistema que nos llamó

Nodo **Respond to Webhook**: devuelve el resultado a quien envió la factura.

```
# RESPUESTA
{ "estado": "OK", "id": … }
```

**Sistema que envía la factura** → POST factura → **n8n** (EBIS Facturas) → estado + id

*El sistema que llama sabe qué pasó con su factura*

**Publicar** el workflow y probar con la **Production URL**:

```
# prueba
…/webhook-test/facturas
# producción
…/webhook/facturas
```

<!-- imagen: diálogo «Publish workflow» con el nombre y la descripción de la versión -->

**Publish** (n8n 2.x): cada publicación es una **versión** con nombre.

---

<!-- diapositiva 64 -->

## El workflow completo (1/2): el canvas

<!-- imagen: canvas del workflow EBIS Facturas completo -->

| 01 | 02-03 | 04 | 05 | 06 | 07 | 08 |
|---|---|---|---|---|---|---|
| **Recibir factura** | **Extraer datos (IA)** | **Validar** | **Clasificar** | **Guardar factura** | **Notificar** | **Responder** |
| Webhook | Information Extractor | IF | Switch | Postgres | Send Email | Respond to Webhook |

---

<!-- diapositiva 65 -->

## El workflow completo (2/2): una ejecución

<!-- imagen: pestaña Executions del workflow con una ejecución fallida abierta -->

*Pestaña <!-- original: segundo_lector.txt -->**Executions** del<!-- /original --> workflow EBIS Facturas (publicado)*

**Recorrido de una ejecución**

1. Abrir la pestaña **Executions**.
2. Elegir la ejecución de la factura.
3. Ver los **datos de cada nodo**: qué entró y qué salió.

**Verde**: nodo ejecutado. **Rojo**: el nodo que falló.

---

<!-- diapositiva 66 -->

## Ejemplo 2: la rama «revisar»

> **Enunciado**  
> *«Cuando una factura cae en "revisar", el responsable debe recibir un email con un resumen en lenguaje natural generado por IA y el motivo»*

| 01 · **Rama «revisar»** | 02 · **Basic LLM Chain** | 03 · **Send Email** | 04 · **Probar** |
|---|---|---|---|
| Partimos de la salida «revisar» del Switch. | Con un prompt de resumen de la factura y el motivo. | Al responsable, con el resumen generado. | Con una factura de 5.000 €. |

<!-- imagen: email recibido de la factura 2026-004 de Tecno Ibérica S.A. en estado revisar -->

**Qué se aprende**: ramas, IA como paso y reutilizar con `$('Nodo')` datos de nodos anteriores.

---

<!-- diapositiva 67 -->

# Robustez, agentes y límites

---

<!-- diapositiva 68 -->

## Cuando algo falla

**Por nodo**

- **Retry On Fail**: número de reintentos y espera entre ellos.
- **On Error**: parar, continuar, o continuar por una salida de error.

**Global**

- Un **Error Workflow** con el nodo **Error Trigger**.
- Avisa por email / Slack cuando **cualquier workflow** falla.

<!-- imagen: ajustes de un nodo con Retry On Fail, On Error y el error tras agotar los reintentos -->

*<!-- original: segundo_lector.txt -->1 Retry On Fail (3 intentos, 2 s) · 2 On Error · 3 el error tras agotar los reintentos<!-- /original -->*

**Extraer datos (IA)** (Retry On Fail: 3 intentos) → **Salida normal** → siguiente nodo · **Salida de error** → avisar

---

<!-- diapositiva 69 -->

## Depurar con el historial de ejecuciones

**Executions**  
Ver qué datos **entraron y salieron** de cada nodo en una ejecución fallida.

**Repetir una ejecución**  
Cargar una **ejecución pasada** en el editor para repetirla con los mismos datos.

**Pin data**  
**Fijar la salida** de un nodo: probar los siguientes sin llamar al LLM ni gastar tokens.

<!-- imagen: ejecución fallida con el nodo de Postgres en rojo: duplicate key value violates unique constraint "facturas_pkey" -->

El nodo en **rojo** guarda el error: número de factura **duplicado** en Postgres.

**Depurar un workflow es mirar los datos, nodo a nodo**

---

<!-- diapositiva 70 -->

## Ejemplo 3: Error Workflow

> **Enunciado**  
> *«Si cualquier workflow falla, quiero un email con el nombre del workflow, el nodo que falló y el mensaje de error»*

| 01 · **Error Trigger** | 02 · **Send Email** | 03 · **Asignarlo** | 04 · **Provocar un fallo** |
|---|---|---|---|
| Nuevo workflow que empieza con el nodo Error Trigger. | Con expresiones del error: workflow, nodo y mensaje. | Como Error Workflow en los ajustes de EBIS Facturas. | Detener el SMTP y comprobar que llega el aviso. |

<!-- imagen: workflow Error Trigger → Avisar al equipo y el email de aviso recibido -->

**Resultado**: aviso automático cuando falle **cualquier workflow**.

---

<!-- diapositiva 71 -->

## Workflows dentro de workflows

**Execute Workflow** llama a un **sub-workflow** reutilizable, p. ej. «Extraer factura».

**Ventajas**

- **Reutilizar**: la misma lógica en varios procesos.
- **Probar por partes**.
- Workflows **más pequeños y legibles**.

**EBIS Facturas** · **Otro workflow** → **Sub-workflow «Extraer factura»**

<!-- imagen: workflow principal con Execute Workflow y el sub-workflow Calcular IVA con su resultado -->

*Workflow principal: el tercer nodo es **Execute Workflow***

*El <!-- original: segundo_lector.txt -->**sub-workflow** recibe<!-- /original --> datos y devuelve su resultado (derecha)*

---

<!-- diapositiva 72 -->

## Informe diario: Schedule Trigger

**Workflow 2: un informe cada mañana**

**Schedule** (cada día a las 8:00) → **Postgres** (facturas del día anterior) → **LLM** (resumen ejecutivo) → **Email** (al responsable)

<!-- imagen: workflow «EBIS · Informe diario» en n8n -->

*El workflow «EBIS · Informe diario» en n8n*

- **Workflow 1 · EBIS Facturas** — Trigger **Webhook**: reacciona a un **evento**
- **Workflow 2 · Informe diario** — Trigger **Schedule**: reacciona a un **horario**

**El mismo sistema reacciona a eventos (webhook) y a horarios (schedule)**

---

<!-- diapositiva 73 -->

## Los nodos de IA de n8n

<!-- imagen: AI Agent con sus sub-nodos OpenAI Chat Model, Simple Memory, Consultar facturas y Structured Output Parser; categoría AI del panel de nodos -->

*AI Agent (nodo raíz) con sus sub-nodos*

Un nodo de IA es un **nodo raíz** al que se conectan **sub-nodos**.

**Sub-nodos**: Chat Model, Memory, Tools, Output Parser, Vector Store.

- **AI Agent**: decide qué herramientas usar
- **Basic LLM Chain**: una llamada al LLM con un prompt
- **Information Extractor**: texto → JSON con campos fijos
- **Text Classifier**: texto → categoría
- **Sentiment Analysis**: tono de un texto
- **Summarization**: resumir textos largos

*Categoría <!-- original: segundo_lector.txt -->**AI** del<!-- /original --> panel*

---

<!-- diapositiva 74 -->

## El nodo AI Agent

Un **agente dentro de n8n**: el LLM decide **qué herramientas usar** y **cuántas veces**.

> **Ejemplo**  
> *«Valida esta factura; si no conoces al proveedor, búscalo en la base de datos»*

| Chat Model | Memory | Tools | Output Parser |
|---|---|---|---|
| El LLM que razona y elige herramientas | Recordar la conversación | Otros nodos o workflows que puede llamar: Postgres, HTTP Request, un sub-workflow… | Formato de salida |

<!-- imagen: AI Agent con sus sub-nodos y su respuesta fijada -->

*Respuesta del agente (salida fijada)*

---

<!-- diapositiva 75 -->

## ¿Cadena fija o agente? La misma tarea, dos formas

| | Cadena (Extractor → IF → Switch) | AI Agent con tools |
|---|---|---|
| **Llamadas al LLM por factura** | 1-2 | 3-6 + planificación |
| **Coste y tiempo** | Bajos | Mayores |
| **Predecible** | Sí | Menos |
| **Casos raros** | Los que hayas previsto | Se adapta |

**«Agente solo donde el camino no se puede dibujar de antemano»**

---

<!-- diapositiva 76 -->

## Patrones con IA dentro de un workflow

1. **Encadenar** · Un LLM extrae → otro resume.  
   LLM: extrae → LLM: resume
2. **Enrutar** · Un clasificador decide la rama.  
   Clasificador → OK · revisar · rechazar
3. **Paralelizar** · Varias ramas a la vez y un Merge al final.  
   Entrada → Rama A · Rama B · Rama C → Merge
4. **Agente como paso** · Un AI Agent resuelve solo la parte abierta del proceso.  
   Paso fijo → AI Agent → Paso fijo

---

<!-- diapositiva 77 -->

## Límites de n8n (1/2): carga y fallos

**Demo en directo: lanzar 200 facturas de golpe con un script**

**Script: 200 facturas** → **Webhook · EBIS Facturas**

**Lo que se ve**

- Ejecuciones **lentas** y difíciles de seguir.
- Un fallo a mitad deja facturas **guardadas sin notificar**.
- Al relanzar, se reprocesan: **errores de duplicado** o avisos repetidos
- Cambiar un prompt **no deja rastro**: sin control de versiones ni tests.

---

<!-- diapositiva 78 -->

## Límites de n8n (2/2): requisitos en producción

| Síntoma | Lo que necesitaríamos |
|---|---|
| **Duplicados** | **Idempotencia** |
| **Fallos a mitad** | **Reintentos por paso** y estados |
| **Cambios sin rastro** | **Git y tests** |
| **200 facturas lentas** | **Paralelismo controlado** |

**«n8n es excelente para prototipar y automatizar. Cuando el workflow crece, conviene pasarlo a código»**

---

<!-- diapositiva 79 -->

<!-- imagen: mapa del mundo con las sedes de EBIS Business Techschool -->

USA
