# Sesión 1: Workflows multiservicio con n8n

Explicación sencilla del día 1 del Tema 11, centrada en las ideas principales. Se construye a partir de los `.md` de `clase_01_workflow_n8n/`: las diapositivas de la sesión y los enunciados de los ejercicios 0 y 1. Lo que se cuenta del entorno (la API de facturas, los scripts, el `docker-compose.yml`) sale del código de `Ejercicios/Enunciado - Ejercicio 0.Desplegar el entorno de n8n/`; no se ha ejecutado.

---

## 0. Dónde estamos

### El tema

El **Tema 11 · Orquestación de agentes y workflows** cambia la pregunta de los temas anteriores. Hasta ahora se construía **un agente**; ahora se trata de **coordinar varios servicios** (correo, una API, una base de datos, un LLM) para que un proceso de negocio funcione solo. La herramienta de esta sesión es **n8n**.

### La idea de toda la sesión

> **Un workflow inteligente es un esqueleto determinista con la IA solo donde aporta.**

Tres frases de las diapositivas lo resumen:

1. **«Los LLMs no sustituyen a los conectores: los aprovechan.»** El LLM entra en el flujo para entender lo que antes tenía que leer una persona (un texto libre, un PDF), pero el camino lo siguen marcando reglas.
2. **Elegir el nivel de autonomía más bajo que resuelva el problema.** Cuanto menos decide el modelo, más barato, rápido y fácil de depurar.
3. **«n8n es excelente para prototipar y automatizar. Cuando el workflow crece, conviene pasarlo a código.»**

### El hilo de la clase

| Bloque | Qué se ve |
|---|---|
| Automatizar procesos | De un script a un workflow, los disparadores, qué es orquestar y qué es una iPaaS |
| Niveles de autonomía | Del nivel 0 (solo reglas) al 4 (un agente que lo planifica todo) |
| n8n: puesta en marcha | Docker Compose con cuatro servicios y el primer arranque |
| Arquitectura de n8n | Nodos, items, expresiones, credenciales y ejecuciones |
| Tutorial | Un workflow de facturas con IA, nodo a nodo |
| Robustez, agentes y límites | Qué hacer cuando algo falla, los nodos de IA y cuándo dejar n8n |

---

## 1. Automatizar procesos

### 1.1 Cuándo basta un script

Una copia de seguridad cada noche a las 3:00 es una tarea **atómica y estable**: una herramienta (la base de datos), un paso, sin decisiones y con el mismo resultado cada noche. Un `cron` que llama a un `backup.sh` es suficiente.

### 1.2 Cuándo no

Ahora otra tarea: *cada email con «factura» en el asunto → descargar el PDF → guardarlo en Drive → avisar*. Hay **varias herramientas**, y cada una trae su API, sus credenciales y sus errores (IMAP con contraseña, un fichero binario, OAuth para Drive, un token para Slack). El script crece con cuatro problemas: autenticación, formatos distintos, errores y reintentos, y mantenimiento.

> **¿Y si esto ocurre 1.000 veces al día?** Ahí es donde aparece el workflow.

### 1.3 Qué es un workflow

**Pasos conectados que se ejecutan de forma automática a partir de un disparador.** Tiene cinco piezas, sea cual sea la herramienta (n8n, Make, Airflow o código a medida):

| Pieza | Qué es | En el ejemplo de las facturas |
|---|---|---|
| **Disparador** | Qué lo arranca | Un email con «factura» en el asunto |
| **Pasos** | Qué se hace | Descargar el PDF, guardarlo en Drive, avisar |
| **Datos** | Qué viaja | El email y su PDF adjunto |
| **Decisiones** | Ramas | ¿Trae PDF adjunto? |
| **Gestión de errores** | Si algo falla | Si Drive falla, reintentar |

### 1.4 Cinco formas de arrancar un workflow

| Disparador | Cómo arranca | Para qué | Lo bueno | Lo malo |
|---|---|---|---|---|
| **Manual** | Una persona pulsa un botón | Probar mientras se construye | Control total | No automatiza nada |
| **Programado** | A una hora o cada cierto tiempo (expresión cron, p. ej. `0 8 * * *`) | Informes, copias de seguridad | Predecible | No reacciona a lo que pasa entre ejecuciones |
| **Webhook** | Otro sistema llama a una URL del workflow cuando ocurre algo (*push*) | Un pago recibido, un formulario | Inmediato | El otro sistema tiene que saber emitir webhooks |
| **Sondeo** (*polling*) | El workflow pregunta cada X minutos «¿hay algo nuevo?» (*pull*) | Un buzón, una API sin webhooks | No necesita que el otro colabore | Latencia, y casi todas las consultas vuelven vacías |
| **Otro workflow** | Un workflow llama a otro como un paso más (sub-workflow) | Reutilizar un proceso | Una sola versión que mantener | Más cosas que seguir al depurar |

### 1.5 Orquestar y iPaaS

**Orquestar** es **coordinar** servicios, no hacer el trabajo: decidir qué se ejecuta, en qué orden, con qué dependencias, qué pasa si falla y cómo se vigila. *Orquestador + definición = workflow en ejecución.*

Una **iPaaS** (*Integration Platform as a Service*) es una plataforma de integración entre sistemas con **conectores ya hechos**. Su ventaja se ve contando conexiones: con 5 sistemas conectados entre sí, hasta **10** integraciones a medida; con una plataforma central, **5**, y una más por cada sistema nuevo.

Tres plataformas con un rasgo cada una:

| Zapier | Make | n8n |
|---|---|---|
| **La más sencilla**: 7.000+ apps, no-code | **Lógica visual más rica**: ramas, bucles, filtros | **Abierta y con IA**: fair-code, autoalojable, código cuando hace falta |
| Solo SaaS, pago por tarea | Solo SaaS, pago por operación | Pago o autoalojable |

### 1.6 Qué cambió con los LLMs

**Antes**, los conectores movían datos con reglas fijas, y lo no estructurado (un texto, un PDF) quedaba fuera: lo interpretaba una persona. **Después**, los mismos conectores llevan **un LLM en medio** que interpreta, y la persona pasa a **supervisar**.

La misma tarea de las facturas, cuatro formas de automatizarla:

| Forma | Quién decide | Desde |
|---|---|---|
| **Script + cron** | Quien programa | Hace décadas |
| **Low-code** (Zapier, Make, n8n) | Bloques visuales con reglas fijas | ~2011 |
| **Workflow + LLM** | El LLM interpreta («¿es una factura?»); **el camino sigue fijo** | ~2023 |
| **Agente** | Recibe un objetivo («archiva las facturas del mes») y **decide los pasos** en bucle: planificar, actuar, observar | ~2024 |

Con un agente, *el workflow ya no solo se dibuja: el agente lo planifica y lo ejecuta*.

### 1.7 Entonces, ¿por qué seguir usando una iPaaS?

Porque la mayoría de los procesos se conocen de antemano. La regla de la clase es el **70 / 30**:

- **70 %**: pasos deterministas (disparadores, reglas, conectores, reintentos). Siempre el mismo camino.
- **30 %**: lo abierto o ambiguo, un paso de LLM o de agente, acotado por **guardrails** (validación, esquema JSON, aprobación humana).

Ejemplo de una clínica de fisioterapia: las citas y la facturación son **deterministas**; clasificar los mensajes de los pacientes es **LLM**; el resumen de la sesión para la historia es **LLM + revisión humana**. El esqueleto determinista aporta **mismo camino siempre, costes predecibles, menos alucinaciones y trazabilidad**.

Y n8n, Zapier y Make ya incluyen agentes: en n8n, el nodo **AI Agent** es un paso más del workflow.

---

## 2. Niveles de autonomía

La pregunta de fondo es **qué decide el LLM**:

| Nivel | Nombre | Qué decide el LLM | Ejemplo de clase |
|---|---|---|---|
| **0** | Automatización basada en reglas | **Nada** | Formulario web → fila en Google Sheets → aviso en Slack |
| **1** | Workflow aumentado con IA | **Interpreta datos** (extrae, resume, traduce, transcribe), pero no el camino | Contrato en PDF → LLM extrae → JSON con los campos |
| **2** | Enrutamiento semántico | **Elige la rama**, entre las que define el diseñador | Email de soporte → LLM clasifica → Facturación / Incidencia técnica / Urgente |
| **3** | Agente acotado dentro del workflow | **Elige las herramientas**, dentro de un paso concreto | «Valida el alta de este proveedor; si faltan datos, búscalos» |
| **4** | Agente orquestador | **Decide el plan completo** y lo reparte entre otros agentes | Claude Code con un agente planificador |

De izquierda a derecha se gana **flexibilidad**; de derecha a izquierda, **predecibilidad, menor coste y depuración más sencilla**.

> **La mayoría de automatizaciones útiles hoy están en los niveles 1 a 3. Criterio de diseño: elegir el nivel más bajo que resuelva el problema.**

Lo que hay que recordar de cada uno:

- **Nivel 1**, el riesgo es que el LLM **invente o se equivoque** al extraer. Se mitiga con **esquema JSON y validación** posterior.
- **Nivel 2**, el riesgo son **categorías mal definidas o solapadas**. La ventaja: las rutas siguen acotadas y auditables.
- **Nivel 3**, se acota con herramientas limitadas, un máximo de iteraciones, salida estructurada y aprobación humana. La frase de la clase: **«Si puedes dibujar el diagrama, probablemente necesitas un workflow. Si no puedes, quizá un agente.»**
- **Nivel 4**, coste y latencia altos y resultados variables: necesita **tests automáticos y aprobación humana**.

---

## 3. n8n: puesta en marcha

### 3.1 Qué es n8n

Una plataforma **visual** de workflows, ampliable con **código** (JavaScript o Python), con licencia **fair-code** (código visible, uso interno gratuito, autoalojable), cientos de integraciones y **nodos de IA nativos** (LLMs, agentes, RAG). Se puede usar en la nube o en tu servidor, y entonces **los datos no salen de casa**.

Frente a las demás: Zapier y Make son SaaS y no se autoalojan; Activepieces es la alternativa open source a Zapier; Windmill y Kestra van «código o YAML primero». La razón de la clase: **«es el estándar de facto en automatización con IA y se puede montar gratis en local»**.

### 3.2 Cuatro servicios con Docker Compose

| Servicio | Puerto | Para qué |
|---|---|---|
| **n8n** | 5678 | El editor y el motor de workflows |
| **postgres** | 5432 | Base de datos (la tabla `facturas`) |
| **mailpit** | 8025 web · 1025 SMTP | **Bandeja de entrada falsa**: recibe los emails del workflow sin enviarlos a nadie |
| **api** | 8000 | EBIS Facturas API, una API de ejemplo (FastAPI) que hace de ERP |

Docker empaqueta cada aplicación con todo lo que necesita; **Docker Compose** levanta los cuatro a la vez con un comando.

### 3.3 La trampa de `localhost`

> **Dentro de un contenedor, `localhost` es el propio contenedor.**

Por eso, **desde n8n** a los demás servicios se llega por su **nombre de servicio**: `postgres:5432`, `mailpit:1025`, `http://api:8000`. **Desde tu navegador**, en cambio, se usa `localhost`, porque los puertos están publicados en tu equipo. Es el error más típico de la sesión (por ejemplo, poner `localhost` en la credencial SMTP).

### 3.4 Primer arranque

1. Se crea la **cuenta de propietario** (el administrador). Vive **en tu instancia**, no en la nube de n8n. La contraseña pide 8+ caracteres, un número y una mayúscula.
2. La pantalla **Overview** tiene la lista de workflows, las pestañas **Credentials** y **Executions** y el botón **Create workflow**.
3. Todo workflow empieza **eligiendo su disparador** («What triggers this workflow?»).

En el editor: el **canvas** donde se dibuja, el panel de nodos (**+**), **Execute workflow** para probar, la pestaña **Executions** con el historial y **Save / Publish**.

---

## 4. Arquitectura de n8n

### 4.1 El nodo y su panel

**Un nodo = un paso.** Hay cuatro tipos:

| Tipo | Qué hace | Ejemplos |
|---|---|---|
| **Trigger** | Arranca el workflow (lleva un rayo a la izquierda) | Webhook, Schedule, Gmail |
| **Acción** | Hace algo en un servicio | Postgres, Slack, HTTP Request |
| **Lógica / core** | Decide o transforma | IF, Switch, Merge, Edit Fields, Code |
| **IA** | Usa un modelo | LLMs, clasificadores, extractores, agentes |

Al abrir un nodo se ve su panel en tres columnas: **INPUT** (lo que llega), **parámetros** y **OUTPUT** (lo que sale).

> **«Siempre puedes ver qué entra y qué sale de cada nodo: es la principal herramienta de depuración.»**

### 4.2 Los datos viajan en items

> **Un nodo se ejecuta una vez por cada item que recibe.**

Si llegan 3 facturas, un nodo «Enviar email» manda **3 emails**. Si quieres **uno solo** con todas, antes las juntas en un item con el nodo **Aggregate**. Cada item tiene `json` (los datos) y `binary` (ficheros), y `$json` es el json del item que se está procesando.

**100 eventos, dos comportamientos:**

| Webhook | Sondeo |
|---|---|
| 100 peticiones → **100 ejecuciones**, en paralelo | 100 emails nuevos → **1 ejecución con 100 items** |
| Sin límite por defecto (o *queue mode* con workers) | Cada nodo procesa los 100 y pasa al siguiente; **un item que falla para el nodo entero** (salvo *On Error → Continue*) |

Mucho volumen a la vez es muchas llamadas al LLM en paralelo, y eso acaba en **error 429** (límite de la API). Tres ajustes para evitarlo:

1. **Concurrencia global**: `N8N_CONCURRENCY_PRODUCTION_LIMIT: "5"` en el `docker-compose.yml` (máximo 5 ejecuciones de producción a la vez; el resto, en cola).
2. **Lotes con pausa**: **Loop Over Items** de 10 en 10 con un **Wait** de 2 s.
3. **Reintentos** en el nodo del LLM: **Retry On Fail**, 3 intentos, 2.000 ms entre ellos.

### 4.3 Expresiones

Lo que va entre `{{ … }}` en cualquier parámetro **se calcula** durante la ejecución:

| Expresión | Qué devuelve |
|---|---|
| `{{ $json.importe }}` | Un campo del item actual |
| `{{ $json.importe * 1.21 }}` | Un cálculo |
| `{{ $('Webhook').item.json.body.email }}` | Un dato **de un nodo anterior concreto** |
| `{{ $now.toFormat('yyyy-MM-dd') }}` | La fecha de hoy |

Truco: arrastrar un campo del panel INPUT a un parámetro escribe la expresión sola.

### 4.4 Los nodos que más se usan

| Grupo | Nodos |
|---|---|
| **Triggers** | Manual, Schedule, Webhook, formulario, chat, apps (p. ej. Gmail), **Error Trigger** (cuando falla otro workflow), **When executed by another workflow** |
| **Acciones** | Una por integración (Postgres tiene 6 acciones y un trigger) y **HTTP Request** para cualquier API REST que no tenga nodo |
| **Transformar** | Edit Fields, Filter, Sort / Limit, Aggregate, Split Out, Date & Time, **Code** |
| **Controlar el flujo** | IF (dos caminos), Switch (varios), Merge, Loop Over Items, Wait, Stop and Error |
| **Utilidades del núcleo** | Execute Workflow, Respond to Webhook, **Send and Wait for approval** (persona en el bucle), Sticky Note |

Y cada nivel de autonomía tiene sus nodos: nivel 0, triggers e IF/Switch; nivel 1, **Information Extractor**, Basic LLM Chain, Summarization; nivel 2, **Text Classifier**, Sentiment Analysis o LLM + Switch; nivel 3, **AI Agent** con herramientas, Structured Output Parser y máximo de iteraciones; nivel 4, AI Agent con AI Agent Tool.

### 4.5 Credenciales

Se guardan **cifradas una sola vez** y se reutilizan en todos los nodos. **Nunca** se escriben dentro de un nodo ni de una expresión: el nodo guarda solo una **referencia**, y por eso un workflow exportado a JSON no lleva las claves.

### 4.6 Probar frente a producción

| Probar | Producción |
|---|---|
| Ejecución manual (**Execute**), paso a paso | El workflow está **publicado** y lo dispara su trigger |
| **Test URL** del webhook (`/webhook-test/…`): solo escucha mientras pruebas | **Production URL** (`/webhook/…`): solo funciona publicado |
| **Save** guarda sin tocar lo que está en producción | **Publish** pone en marcha una **versión con nombre** |

Dos herramientas para depurar: la pestaña **Executions** (el historial de cada ejecución con sus datos) y el **pin data** (fijar la salida de un nodo para seguir probando sin volver a llamar al LLM; se ve como un banner morado).

---

## 5. El tutorial: un workflow de facturas con IA

### 5.1 Qué se construye

Un proceso de negocio completo, nodo a nodo:

```
Webhook → Extraer datos (IA) → Validar (IF) → Clasificar (Switch) → Postgres → Email → Respond to Webhook
                                                  OK · revisar · rechazar
```

| Paso | Nodo | Qué hace | La idea |
|---|---|---|---|
| 01 · Recibir factura | **Webhook** (`POST /facturas`) | Recibe el texto de la factura, en `body.texto` | El workflow se convierte en un servicio HTTP |
| 02-03 · Extraer datos | **Information Extractor** + un Chat Model | Convierte el texto libre en un JSON con `numero`, `proveedor`, `cif`, `fecha`, `base`, `iva`, `total` | **Nivel 1**: el LLM no decide el camino, solo convierte texto en datos |
| 04 · Validar | **IF** | `total > 0`, `cif` no vacío (y `base + iva ≈ total`) | **Lo que se puede escribir como regla no necesita IA** |
| 05 · Clasificar | **Switch** | Menos de 1.000 € → OK; 1.000 € o más → revisar | Determinista |
| 06 · Guardar | **Postgres** (Insert) | Guarda la factura con su estado | Mejor **«Insert or Update»** por número, para no duplicar si se relanza |
| 07 · Notificar | **Send Email** (Mailpit) | Avisa con el estado en el asunto | Asunto y cuerpo con expresiones |
| 08 · Responder | **Respond to Webhook** | Devuelve `{ "estado": …, "id": … }` | El sistema que llama sabe qué pasó con su factura |

Sin esquema, el LLM contesta *«…el total asciende a 1.210 euros…»* y el siguiente nodo no sabe dónde está el total. **Con esquema**, `{{ $json.total }}` funciona en todas las ejecuciones.

### 5.2 Switch o clasificador con IA

| | Reglas (Switch) | IA (Text Classifier) |
|---|---|---|
| **Coste** | Ninguno | Una llamada al LLM por factura |
| **Explicabilidad** | Total: la regla está escrita | Menor: conviene pedir también el motivo |
| **Casos ambiguos** | Solo cubre lo que tenga regla | Los resuelve mejor |
| **Cuándo usarlo** | El criterio se puede escribir | El criterio depende del significado |

### 5.3 Los ejemplos que amplían el tutorial

- **Ejemplo 1 · «Hola, workflow»**: Manual Trigger → HTTP Request a una API pública (tipos de cambio) → Edit Fields con un campo calculado.
- **Ejemplo 2 · La rama «revisar»**: cuando una factura cae en revisar, un **Basic LLM Chain** escribe un resumen en lenguaje natural con el motivo y se envía al responsable. Enseña ramas, IA como un paso más y `$('Nodo')`.
- **Ejemplo 3 · Error Workflow**: un workflow aparte que empieza con **Error Trigger** y manda un email con el workflow, el nodo y el mensaje de error de **cualquier** workflow que falle.
- **Informe diario**: otro workflow con **Schedule** (cada día a las 8:00) → Postgres (las facturas de ayer) → LLM (resumen ejecutivo) → Email. El mismo sistema reacciona a **eventos** (webhook) y a **horarios** (schedule).

---

## 6. Robustez, agentes y límites

### 6.1 Cuando algo falla

- **Por nodo**: **Retry On Fail** (cuántos reintentos y cuánto esperar) y **On Error** (parar, continuar o salir por una rama de error para avisar).
- **Global**: un **Error Workflow** con el nodo Error Trigger que avisa cuando falla cualquier workflow.

Para depurar: **Executions** para ver qué entró y salió de cada nodo de una ejecución fallida (el nodo que falló sale en rojo, por ejemplo con un número de factura **duplicado** en Postgres), **repetir** una ejecución pasada con los mismos datos y **pin data** para no gastar tokens.

> **Depurar un workflow es mirar los datos, nodo a nodo.**

**Sub-workflows** (Execute Workflow): la misma lógica (p. ej. «Extraer factura») desde varios procesos, probada por partes y en workflows más pequeños.

### 6.2 Los nodos de IA y el AI Agent

Un nodo de IA es un **nodo raíz** al que se le enchufan **sub-nodos**: Chat Model, Memory, Tools, Output Parser y Vector Store. El **AI Agent** es un agente dentro de n8n: el LLM decide **qué herramientas usar y cuántas veces** (por ejemplo, «valida esta factura; si no conoces al proveedor, búscalo en la base de datos»).

¿Cadena fija o agente para lo mismo?

| | Cadena (Extractor → IF → Switch) | AI Agent con tools |
|---|---|---|
| Llamadas al LLM por factura | 1-2 | 3-6 + planificación |
| Coste y tiempo | Bajos | Mayores |
| Predecible | Sí | Menos |
| Casos raros | Los que hayas previsto | Se adapta |

> **«Agente solo donde el camino no se puede dibujar de antemano.»**

Cuatro patrones para meter IA en un workflow: **encadenar** (un LLM extrae, otro resume), **enrutar** (un clasificador decide la rama), **paralelizar** (varias ramas y un Merge) y **agente como paso** (un AI Agent solo en la parte abierta, entre pasos fijos).

### 6.3 Los límites de n8n

La demo de clase lanza **200 facturas de golpe**. Lo que se ve: ejecuciones lentas y difíciles de seguir, un fallo a mitad que deja facturas guardadas **sin notificar**, duplicados o avisos repetidos al relanzar y prompts cambiados **sin rastro**.

| Síntoma | Lo que haría falta |
|---|---|
| Duplicados | **Idempotencia** |
| Fallos a mitad | **Reintentos por paso** y estados |
| Cambios sin rastro | **Git y tests** |
| 200 facturas lentas | **Paralelismo controlado** |

> **«n8n es excelente para prototipar y automatizar. Cuando el workflow crece, conviene pasarlo a código.»**

---

## 7. Los ejercicios de la sesión

### 7.1 Ejercicio 0 · Desplegar el entorno y un primer workflow

Sin IA. Se trata de dominar el despliegue, las credenciales y la mecánica del editor.

1. **Desplegar**: construir la imagen de la API (`docker build -t ebis-facturas-api .` en `ebis-facturas/`) y levantar los cuatro servicios (`docker compose up -d` en `ebis-n8n/`). La imagen de la API **no se descarga de ningún registro**: si no se construye antes, sale `pull access denied`.
2. **Cuenta de propietario** de n8n.
3. **Dos credenciales**: **SMTP Mailpit** (host `mailpit`, puerto 1025, sin SSL) y **EBIS API key** (tipo Header Auth, cabecera `X-API-Key` con `ebis-demo-2026`).
4. **Un workflow de cuatro nodos**: Trigger manual → **Edit Fields** con los ocho campos de una factura → **HTTP Request** `POST http://api:8000/facturas` con `{{ JSON.stringify($json) }}` → **Send Email** a contabilidad.
5. **Comprobar** en Mailpit (el aviso) y en la API (`GET /facturas`).

Lo que enseña: el email puede usar el campo `creado`, que **no existía** en los datos de partida, porque `$json` en ese nodo ya es **la respuesta de la API**. Y si se ejecuta otra vez, la API **actualiza** la factura en lugar de duplicarla (el número es su identificador).

### 7.2 Ejercicio 1 · Workflow de facturas con IA

Es el tutorial de la clase, con una diferencia: la factura **se registra en la API** (no directamente en Postgres) y antes se **consulta el maestro de proveedores**. La idea que el enunciado pone delante: **un esqueleto determinista con un único paso de IA acotado**; el LLM solo convierte texto libre en un JSON con esquema fijo, y todas las decisiones las toman nodos con reglas.

```
Recibir factura (Webhook) → Extraer datos (IA) → Validar (IF) ─false→ Estado: rechazar ─┐
                                                   └true→ Consultar proveedor → Clasificar (Switch) ─OK→ Estado: OK ─┤
                                                                                                └revisar→ Estado: revisar ─┤
                                                     Registrar en la API → Notificar → Responder ←───────────────────┘
```

Las reglas de decisión:

| Estado | Condición |
|---|---|
| **rechazar** | El total no es mayor que 0, o falta el CIF |
| **OK** | Total menor de 1.000 € y proveedor homologado |
| **revisar** | 1.000 € o más, proveedor no homologado o no dado de alta |

Cuatro detalles que son la clave del ejercicio:

- **El webhook contesta al final**: con *Respond = Using 'Respond to Webhook' Node*, quien envía la factura recibe el resultado del proceso, no un simple «recibido».
- **Never Error** en *Consultar proveedor*: si el CIF no existe, la API responde **404**, y por defecto eso pararía el workflow. Con Never Error, el error llega como un item normal (sin `homologado`) y el Switch lo manda a **revisar**.
- **`$('Extraer datos (IA)').item`**: el item que llega al Switch es la respuesta de la API de proveedores, así que la factura ya no está en `$json`. Se vuelve al nodo que la produjo; n8n sabe qué item corresponde porque **cada item conserva su relación con los anteriores**.
- **La salida *fallback* del Switch** se renombra a «revisar»: todo lo que no cumpla la regla OK cae ahí.

Para probar, el script `factura.sh` envía cuatro facturas. Según los datos del maestro de proveedores de la API (`db.py`), el resultado esperado es:

| Caso | Factura | Proveedor en el maestro | Estado |
|---|---|---|---|
| `ok` | F-001 · Suministros Levante SL · 484 € | B12345678, homologado | **OK** |
| `revisar` | F-002 · Servicios Cloud Iberia SA · 5.000 € | A11223344, homologado | **revisar** (importe) |
| `no-homologado` | F-004 · Consultoría Norte SL · 242 € | B99887766, **no** homologado | **revisar** (proveedor) |
| `rechazar` | F-003 · Consultoría Norte SL · sin CIF | — | **rechazar** |

Y una prueba extra: un CIF que no está en el maestro (B55554444) → 404 → **revisar**.

---

## Idea clave

> **Primero el camino, después la IA: un workflow es un esqueleto de reglas con un LLM solo donde hay que entender algo.**

Un script basta para una tarea de una herramienta; cuando entran varios servicios, un workflow con sus cinco piezas (disparador, pasos, datos, decisiones y errores) los coordina. Los LLMs no sustituyen a esos conectores: los aprovechan para leer lo que antes leía una persona. Se elige siempre **el nivel de autonomía más bajo que resuelva el problema**: en las facturas, el LLM solo extrae los datos (nivel 1), y validar y clasificar lo hacen reglas, que son gratis, rápidas y siempre dan lo mismo. Un agente, solo donde el camino no se puede dibujar. Y cuando el workflow crece y necesita idempotencia, reintentos por paso, git y tests, toca pasarlo a código.

## Resumen de la sesión

- **Workflow**: pasos conectados que arrancan solos con un **disparador** (manual, programado, webhook, sondeo u otro workflow). **Orquestar** es coordinar servicios; una **iPaaS** lo hace con conectores ya hechos.
- **Niveles de autonomía**: 0 reglas, 1 el LLM interpreta, 2 elige la rama, 3 elige herramientas, 4 decide el plan. La mayoría de lo útil está en 1-3; se elige el más bajo que funcione. Regla del **70 / 30**: esqueleto determinista y un paso abierto con guardrails.
- **n8n**: visual, fair-code, autoalojable y con nodos de IA. En Docker Compose con Postgres, Mailpit y una API; **desde n8n, nombres de servicio, nunca `localhost`**.
- **Arquitectura**: un nodo es un paso; los datos viajan en **items** y un nodo se ejecuta una vez por item; las **expresiones** `{{ }}` leen datos del item o de nodos anteriores; las **credenciales** se guardan aparte y cifradas; **Save** no es **Publish**, y la Test URL no es la Production URL.
- **Tutorial**: Webhook → Information Extractor (con esquema) → IF → Switch → guardar → email → responder. Lo que se puede escribir como regla, sin IA.
- **Robustez**: reintentos y On Error por nodo, Error Workflow global, historial de ejecuciones y pin data para depurar.
- **Agentes**: AI Agent solo donde el camino no se puede dibujar; cuesta más llamadas y es menos predecible.
- **Límites**: con volumen aparecen duplicados, fallos a mitad y cambios sin rastro. **n8n para prototipar; código cuando crece.**
