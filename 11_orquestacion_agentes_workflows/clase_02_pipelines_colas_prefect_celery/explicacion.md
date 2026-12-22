# Sesión 2: Pipelines de datos y colas con Prefect y Celery

Explicación sencilla del día 2 del Tema 11, centrada en las ideas principales. Sale de las diapositivas (`Tema11_S2_Pipelines_Prefect_Celery.md`), de los enunciados de los ejercicios 2 y 3 (`practicas/2_pipeline_prefect.pdf` y `practicas/3_colas_celery.pdf`) y del código de `practicas/ebis-pipelines/` y `practicas/ebis-facturas/`. No se ha ejecutado nada: los tiempos y resultados que aparecen son los de las diapositivas y los enunciados. Los ejemplos marcados *ilustrativo* son míos, para entender la idea.

---

## 0. Dónde estamos

### Lo que pasó en la sesión 1

En la sesión 1 se montó con **n8n** un workflow de facturas: llega una factura por webhook, un LLM extrae los datos, unas reglas deciden si está OK, hay que revisarla o se rechaza, y se registra en una API que hace de ERP. Todo se dibujaba en un **lienzo**, nodo a nodo. Y la sesión acababa con una advertencia: *cuando el workflow crece, conviene pasarlo a código*.

### La pregunta de esta sesión

¿Qué pasa cuando ya no es **una** factura, sino **10.000 cada noche**? Aparecen problemas que en n8n no se veían:

- Una llamada al modelo tarda segundos: 10.000 seguidas son **horas**.
- El modelo **falla** de vez en cuando (está saturado, o te pasas del límite de uso).
- Cada llamada **se paga**: repetir trabajo es pagar dos veces.

### La idea de toda la sesión

> **El modelo aporta la inteligencia; el pipeline y la cola hacen que funcione todos los días.**

La sesión enseña **dos herramientas que resuelven dos problemas distintos**:

| Herramienta | Problema que resuelve | Frase de la clase |
|---|---|---|
| **Prefect** | Un **proceso de varios pasos** que hay que ejecutar en orden, en paralelo donde se pueda, y recuperar si falla | «Prefect cuando importa **el proceso**» |
| **Celery** | **Muchas tareas sueltas** que llegan sin parar y hay que repartir entre varios trabajadores | «Celery cuando importa **el caudal**» |

No son alternativas: son **dos niveles** que se combinan.

### El hilo de la clase

| Bloque | Qué se ve |
|---|---|
| Pipelines de datos | Por qué pasar del lienzo al código; ETL/ELT; batch y streaming |
| Grafos y DAG | La teoría que usa cualquier orquestador: dependencias, orden, paralelismo y ruta crítica |
| Prefect: flows y tasks | Cómo se escribe un pipeline en Python con `@flow` y `@task` |
| Tutorial pipeline Prefect | El lote nocturno de facturas: paralelo, reintentos, caché, informe y programación |
| Colas con Celery | Productor, cola y workers; repartir trabajo y escalar |
| Robustez y escalado | Qué pasa si un worker muere, idempotencia, límites de ritmo y cómo combinar Prefect y Celery |

---

## 1. Pipelines de datos

### 1.1 Qué es un pipeline

Un **pipeline de datos** es una serie de pasos que **mueven y transforman datos** de un origen a un destino, de forma **automática y repetible**. Casi siempre son tres tipos de paso:

**Extraer** (leer de las fuentes) → **Transformar** (limpiar, cruzar, calcular) → **Cargar** (guardar en el destino)

El ejemplo de la clase es un **informe diario de ventas**: se leen los pedidos (de una API), los tipos de cambio (otra API) y el catálogo (un CSV); se limpian y se unen; y el resultado va a un informe y a un almacén de datos.

### 1.2 Por qué en código y no en un lienzo

Con 10.000 documentos cada noche, el proceso pide cosas que se controlan mejor en código:

| Lo que pide el proceso | Cómo se resuelve en código |
|---|---|
| Miles de llamadas al modelo | **Paralelismo controlado**: cuántas a la vez |
| Un fallo a mitad del proceso | **Reanudar desde el fallo**: cada paso guarda su resultado |
| Relanzar duplica registros | **Idempotencia**: repetir un paso no cambia el resultado |
| Cambios sin rastro | **Git, revisión y tests**: el proceso se versiona como código |

En un **framework de pipelines** el proceso son funciones normales de Python marcadas con un **decorador**. Se gana control, tests y paralelismo real; se pierde la edición visual y los conectores listos (hace falta saber programar).

### 1.3 Los tres riesgos de meter un LLM

Un modelo de lenguaje es un servicio externo **lento, que falla y que se paga por uso**. Cada riesgo tiene su remedio, y la sesión entera va de esos tres remedios:

| Riesgo | Remedio |
|---|---|
| **Lento**: segundos por llamada | **Paralelismo y colas** |
| **Falla**: errores temporales (503) y límites de ritmo (429) | **Reintentos y límites de ritmo** |
| **Se paga**: repetir es pagar dos veces | **Caché y reanudar sin repetir** |

> **¿Qué son 503 y 429?** Dos códigos de error HTTP. **503** = «el servicio está saturado, prueba luego». **429** = «vas demasiado rápido, te has pasado de tu límite». Los dos son **transitorios**: si esperas y repites, suele funcionar.

### 1.4 ETL y ELT

Es el orden de los dos últimos pasos:

- **ETL** (*Extract, Transform, Load*): se transforma **antes** de cargar. Al destino solo llegan datos limpios y validados. Si cambias la transformación, hay que reprocesar desde el origen.
- **ELT** (*Extract, Load, Transform*): se carga **en bruto** y se transforma **dentro** del almacén (con SQL). El dato bruto queda guardado y se puede volver a transformar, a cambio de más coste de cómputo. Es lo típico en almacenes en la nube (BigQuery, Snowflake).

El caso de las facturas es **ETL**: se extraen los datos con el LLM, se validan y solo entonces se registran.

### 1.5 Batch y streaming

- **Batch (por lotes)**: se acumulan los datos y se procesan juntos, a una hora (por ejemplo, cada noche a las 02:00). Resultado en minutos u horas; sencillo y solo cuesta mientras se ejecuta. Herramienta típica: un **orquestador**.
- **Streaming (flujo continuo)**: cada dato se procesa al llegar; resultado en segundos, pero más complejo y siempre encendido.
- En medio, el **micro-batch**: lotes pequeños cada pocos minutos.

Regla de la clase: **batch mientras esperar unos minutos sea aceptable**. Las facturas que llegan de noche y deben estar registradas por la mañana son un caso claro de batch.

### 1.6 Lo que exige un pipeline en producción

Seis cosas: **dependencias** (qué va antes de qué), **paralelismo** (varias tareas a la vez, con un máximo), **reintentos** (repetir solo el paso que falló), **estado** (qué terminó y qué no), **reanudar** (seguir sin repetir lo hecho) y **observabilidad** (logs, duración, alertas).

Para resolverlas todas, el orquestador ve el pipeline como **un grafo de pasos y dependencias**. Por eso el siguiente bloque es de grafos.

---

## 2. Grafos y DAG

Este bloque es teoría, pero es **la** idea que hace funcionar a cualquier orquestador. Se construye en seis escalones con el mismo ejemplo de 7 tareas del informe de ventas: **A** pedidos, **B** cambios, **C** catálogo, **D** limpiar, **E** unir, **F** informe, **G** cargar.

```
A · pedidos ─▶ D · limpiar ─┐
B · cambios ────────────────┼─▶ E · unir ─┬─▶ F · informe
C · catálogo ───────────────┘             └─▶ G · cargar
```

### 2.1 Grafo: nodos y aristas

Un **grafo** son **nodos** (elementos: ciudades, personas, **tareas**) unidos por **aristas** (relaciones). Un mapa de carreteras es un grafo. Sirve para dibujar y también para calcular, pero todavía no dice nada de orden.

### 2.2 Dirigido: quién necesita a quién

Si las aristas tienen **flecha**, el grafo es **dirigido**. `A → D` significa «D necesita que A haya terminado». Se dice que A es **upstream** (va antes) de D, y D es **downstream** (va después) de A.

### 2.3 Acíclico: sin vueltas atrás

Un **ciclo** es un camino de flechas que vuelve al punto de partida. Si A necesita a E y E necesita a A, **ninguna puede empezar**: se esperan la una a la otra para siempre. Por eso un workflow **no admite ciclos**.

Un grafo dirigido y sin ciclos se llama **DAG** (*Directed Acyclic Graph*). **Un pipeline es un DAG.**

### 2.4 Orden topológico: en qué orden las lanzo

Como no hay ciclos, siempre existe al menos un orden válido donde cada tarea va después de todas las que necesita. Se calcula así: tomar las tareas sin dependencias pendientes, ejecutarlas, quitar sus flechas y repetir. Puede haber varios órdenes válidos (`A B C D E F G` o `C A D B E G F`).

### 2.5 Niveles: qué puede ir a la vez

Si agrupas las tareas por «cuántos pasos tienen detrás», las de un **mismo nivel** no dependen entre sí y pueden ir **en paralelo**:

| Nivel 0 | Nivel 1 | Nivel 2 | Nivel 3 |
|---|---|---|---|
| A, B, C | D | E | F, G |

El nivel más ancho dice cuántos *workers* (procesos que ejecutan tareas) se aprovechan como mucho: aquí, 3.

### 2.6 Ruta crítica: dónde merece la pena optimizar

Si A, B y C duran 3 min, D, E y G 2 min y F 1 min:

- **En serie** (una detrás de otra): 16 min.
- **En paralelo**: 9 min, que es el camino más largo, **A → D → E → G**. Ese camino es la **ruta crítica**.

Consecuencias: **más workers no bajan de 9 minutos**; acelerar A, D, E o G sí baja el total; acelerar B, C o F **no cambia nada**.

### 2.7 Lo que el DAG le da al orquestador

Gracias al grafo, si falla D: paran E, F y G (dependen de D), pero B y C terminan; se **reintenta solo D**; al relanzar, **lo terminado no se repite**; y se sabe de dónde viene cada dato (**linaje**).

> **El grafo es la información que permite recuperar un fallo sin rehacerlo todo.**

### 2.8 DAG estático y DAG dinámico

- **Estático**: el grafo se declara completo **antes** de ejecutar (siempre 3 tareas). Se puede revisar antes de lanzarlo, pero no se adapta a datos de tamaño variable. Es el estilo de **Apache Airflow** (`a >> b`).
- **Dinámico**: el grafo se construye **mientras** se ejecuta, según los datos: una tarea por cada fichero recibido, sean 3 o 300. Es el estilo de **Prefect**.

Dos palabras que se repiten toda la sesión:

- **Fan-out**: una tarea se **reparte** en N tareas en paralelo.
- **Fan-in**: los N resultados se **reúnen** en una sola tarea.

Las herramientas más conocidas: Airflow (la más extendida, DAG declarado y por horarios), Dagster (orientada a los datos que existen), **Prefect** (Python puro, DAG dinámico; la que se usa en clase) y Temporal (procesos de días o semanas).

---

## 3. Prefect: flows y tasks

### 3.1 Qué es Prefect

Un **orquestador de pipelines en Python**: escribes funciones normales y les pones dos decoradores, `@flow` y `@task`. Tiene dos partes:

- El **SDK**: la librería con la que se escribe el pipeline.
- El **servidor**: una API más una interfaz web (autoalojable y gratis; o Prefect Cloud, de pago).

Frente a un script con `cron`, aporta **reintentos, caché, paralelismo, historial e interfaz**.

Una idea importante de la arquitectura: **el servidor orquesta y guarda metadatos (estados y logs), pero el código corre en otra máquina y Prefect no ve tus datos**.

### 3.2 Flow y task

- **`@flow`**: la función que orquesta. Convierte la función en un pipeline observable; cada vez que la llamas es un **flow run**. Con `log_prints=True`, cada `print` sale como log en la interfaz. Si los parámetros tienen tipo (`paralelo: bool`), Prefect los valida y genera un formulario para lanzarlo desde la web.
- **`@task`**: un **paso** del flow. Es la unidad de **reintento, de caché y de observación**.

Criterio para decidir qué es una task: **una por cada operación que puede fallar o tardar por separado** (una llamada a una API, una consulta). Demasiadas tasks diminutas añaden sobrecarga; una función normal sirve solo para ordenar el código.

### 3.3 Estados

Cada ejecución pasa por estados: **Scheduled** (programada) → **Running** → **Completed**. Si lanza una excepción, **Failed** (y con reintentos vuelve a Running). Si el resultado sale de la caché sin ejecutar, **Cached**. Hay más (Pending, Retrying, Crashed, Cancelled…).

### 3.4 Ejecutar a la vez: `.submit()` y los futures

- `tarea(x)` ejecuta y **espera** el resultado.
- `tarea.submit(x)` **lanza** la tarea y devuelve al instante un **future**.

> **Future** = un «vale» por un resultado que todavía no existe. `.result()` espera a que esté y te lo da. *(Ilustrativo: como el tique de la tintorería; te lo dan al momento y recoges la ropa cuando está lista.)*

Con tres extracciones de 3 s: en serie, 9 s; con `.submit()`, 3 s. Por defecto Prefect usa **hilos**, ideales para esperar a una API. Hay que resolver los futures (`.result()` o `.wait()`) antes de salir del flow.

> **Hilos y procesos.** Un **proceso** es un programa en marcha con su propia memoria. Un **hilo** es una línea de ejecución dentro de un proceso; los hilos comparten memoria. Regla práctica de la clase: **esperar → hilos; calcular → procesos**.

### 3.5 Cómo dibuja Prefect el DAG

**No hay que declarar el grafo.** Cuando le pasas a una task el future de otra (`d = limpiar.submit(a)`), Prefect entiende que hay una flecha `a → d`. **Pasar un future = dibujar una arista.** Por eso el grafo es dinámico: un `if` o un `for` de Python lo cambian.

### 3.6 `.map()`: una task por elemento

`tarea.map(lista)` crea **una task run por cada elemento** de la lista, todas a la vez, y devuelve una lista de futures en el mismo orden. Es el **fan-out dinámico**: el número de tareas lo deciden los datos. Si encadenas otro `.map()`, se mantiene la relación elemento a elemento. Cuidado: 10.000 elementos son 10.000 tasks; hay que limitar cuántas van a la vez o procesar por lotes.

### 3.7 Ejemplo 1 de clase: el DAG que se dibuja solo

El informe de ventas en serie y en paralelo, **con el mismo código de negocio**: de **16 s a 9 s**. El grafo de los dos runs tiene las mismas flechas; solo cambia que en paralelo se ven los niveles y la ruta crítica.

---

## 4. Tutorial: el lote nocturno de facturas con Prefect

El caso: **cada noche llegan 40 facturas en texto libre y por la mañana tienen que estar registradas**. El pipeline:

```
Leer lote ─▶ Extraer con LLM ─▶ Validar (API) ─▶ Registrar (API) ─▶ Informe
             (una task por factura, en paralelo: fan-out)        (las reúne: fan-in)
```

Tiene que cumplir tres cosas: ir **en paralelo**, ser **tolerante a fallos** (si el LLM falla, el lote termina igual) y ser **relanzable sin coste** (repetir no vuelve a pagar tokens).

### 4.1 Pasos 1-2 · Leer y extraer con `.map()`

`extraer.map(textos)` lanza una extracción por factura. El LLM devuelve una **salida estructurada**: un esquema obliga al modelo a devolver siempre los mismos campos (número, proveedor, CIF, fecha, base, IVA, total). Así el paso siguiente sabe qué recibe. Si el modelo falla, la task lanza una excepción y queda en **Failed** (se podrá reintentar).

### 4.2 Pasos 3-4 · Validar y registrar con la API

Las **reglas viven en la API** (la misma EBIS Facturas API de la sesión 1), no en el pipeline: el pipeline solo las invoca, y así se prueban por separado. `POST /facturas/validar` devuelve el estado sugerido (OK, revisar o rechazar) y `POST /facturas` registra: **201** si es nueva, **200** si ya existía. Registrar dos veces la misma factura **no la duplica**.

### 4.3 Reintentos

`retries=4` = hasta cuatro intentos más si la task lanza una excepción. La espera puede ser fija o **exponencial** (1, 2, 4, 8 s): si el servicio está saturado, insistir al mismo ritmo lo empeora. `with_options(...)` hace una **copia** de la task con otras opciones sin tocar su código.

Cuándo reintentar: **solo errores transitorios y solo tareas repetibles**.

En el Ejemplo 2 de clase, con un 30 % de fallos inyectados: sin reintentos fallan 12 de 40 y el flow acaba en Failed; con 4 reintentos, 40 de 40 (con 63 peticiones: los reintentos también cuentan).

### 4.4 Caché: relanzar sin volver a pagar

Sin caché, el resultado de cada task vive en memoria y se pierde al acabar: relanzar repite todas las extracciones. Con caché, cada resultado se guarda con una **clave**:

```
texto de la factura + código de la task ─▶ huella (hash) ─▶ ¿ya hay un resultado con esa clave?
                                                              sí → se lee (Cached, 0 llamadas)
                                                              no → se ejecuta y se guarda
```

`cache_policy` decide **qué entra en la clave**. La elegida en clase es `INPUTS + TASK_SOURCE`: los argumentos y el código de la función. Si cambia el texto de una factura o el código de `extraer()`, se vuelve a extraer; si no, se reutiliza. (La política por defecto incluye además la propia ejecución, así que al relanzar no reutilizaría nada.) `cache_expiration` pone caducidad.

**Cuándo no usar caché**: si el resultado depende del momento (leer una bandeja de entrada, consultar el stock).

El paso a paso de clase: se paran la API de negocio, el lote paga las 40 extracciones y falla al validar; se vuelve a arrancar la API y se relanza: **0 llamadas al modelo, coste 0 $**. Y si cambias una factura, solo se paga esa.

### 4.5 Paso 5 · Informe con artifacts

Además de los logs, una task puede publicar **artifacts**: resultados legibles en la interfaz de Prefect (una tabla, un texto Markdown, una barra de progreso, un enlace o una imagen). El informe publica una tabla con las facturas y su estado, y un resumen con el coste.

### 4.6 Deployments: programarlo cada noche

Un **deployment** guarda en el servidor **qué flow lanzar, cuándo y con qué parámetros**:

```python
lote_facturas.serve(
    name="nocturno",
    schedules=[Cron("0 2 * * *", timezone="Europe/Madrid")],   # cada noche a las 02:00
    parameters={"n": 10, "reintentos": 3},
)
```

Se puede lanzar solo (por horario), desde la interfaz (**Quick run** con los parámetros por defecto o **Custom run** con otros) o desde la terminal (`prefect deployment run`).

Ojo con una idea clave: **el servidor programa las ejecuciones, pero no ejecuta código**. Alguien tiene que recoger el trabajo:

- **`serve`**: un proceso siempre encendido en una máquina que ejecuta todos los runs. Para empezar y equipos pequeños.
- **Work pool + worker**: el worker pregunta si hay trabajo y lanza cada run en su propio contenedor. Para producción: aislamiento y escalado.

Si el proceso `serve` no está en marcha, las ejecuciones programadas esperan.

### 4.7 Eventos y automations

Una **automation** = **trigger** (qué evento esperamos) + **acción** (qué hacemos). Un evento puede ser interno (un flow terminó, un worker se cayó) o propio: cualquier programa puede emitirlo con `emit_event(...)`.

El ejemplo de clase: el deployment nocturno además escucha el evento `ebis.lote.recibido`. Cuando otro script lo emite, arranca un flow run que nadie ha lanzado a mano. **El mismo flow responde a un horario y a un evento**: no hay que esperar a las 02:00 si el lote ya ha llegado.

---

## 5. Colas con Celery

### 5.1 El problema: una petición que tarda demasiado

Un usuario sube **200 facturas** a una API y procesarlas tarda **4 minutos**. Pasan tres cosas malas: la conexión HTTP **caduca** antes de terminar; el usuario **reintenta** y el trabajo se hace dos veces; y mientras tanto el servidor **no atiende a nadie más**.

> **Quien pide el trabajo no debería esperar a quien lo ejecuta.**

### 5.2 Productor, cola y consumidor

La solución es una **cola** en medio:

```
Cliente ─▶ Productor (la API: encola) ─▶ Cola (mensajes en espera) ─▶ Worker 1 / Worker 2 / Worker 3
       ◀── 202 + id
```

La API **responde al instante** con *202 Accepted* y un **identificador**; el trabajo lo hacen los **workers** (consumidores) cuando pueden; y el cliente consulta el estado con ese identificador. La cola absorbe los picos. El precio: el resultado llega más tarde y hay más piezas que operar.

*Ilustrativo:* es la cocina de un restaurante. El camarero (productor) apunta la comanda, la cuelga en el pasaplatos (cola) y vuelve a atender mesas; los cocineros (workers) van cogiendo comandas. Si hay mucha gente, se ponen más cocineros, no más camareros esperando en la cocina.

### 5.3 El broker y el ack

El **broker** es el servicio que **guarda los mensajes** de la cola hasta que un worker confirma que los ha atendido. Esa confirmación es el **ack** (*acknowledgement*): con ack, el broker borra el mensaje. Opciones: **Redis** (simple y rápido; el de clase), RabbitMQ (más garantías) o Amazon SQS (gestionado).

### 5.4 Qué es Celery

Una **cola de tareas distribuida para Python**. Sus piezas:

| Pieza | Qué hace |
|---|---|
| **Aplicación** | Define las tareas (`@app.task`) |
| **Broker** | Guarda los mensajes (Redis) |
| **Worker** | Ejecuta las tareas |
| **Result backend** | Guarda el estado y el resultado de cada tarea (también Redis; caducan en 1 día) |
| **Beat** | Planificador: envía tareas a la cola según un horario |

Enviar una tarea es una línea: `procesar.delay(7)` la mete en la cola y devuelve al momento un objeto con su `id`. Los argumentos viajan como JSON: hay que enviar **identificadores, no objetos grandes**.

Estados de una tarea: PENDING, STARTED, SUCCESS, FAILURE, RETRY, REVOKED (cancelada). Trampa: **PENDING no significa «en cola»**; es lo que responde el backend para cualquier `id` que no conoce.

### 5.5 Workers y concurrencia

`celery -A tareas worker -c 4` arranca un worker con 4 procesos: **`-c` decide cuántas tareas ejecuta a la vez cada worker**. Hay dos tipos de *pool*: `prefork` (procesos, para tareas que calculan) y `threads` (hilos, para tareas que esperan, como llamar a una API). Misma regla de antes: esperar → hilos, calcular → procesos.

Para escalar hay dos formas con la **misma capacidad**: 4 contenedores con `-c 1` o 1 contenedor con `-c 4` (capacidad = contenedores × `-c`). La diferencia: si cae un contenedor, en la primera pierdes 1 de 4 huecos y en la segunda los 4.

**Flower** es el monitor web de la cola: workers en línea, historial de tareas y mensajes esperando. Si la cola crece sin parar, **faltan workers**.

En el Ejemplo 3 de clase, 60 tareas de 1 s: con 1 worker, 60,4 s; con 5 workers, 12,2 s, **sin tocar el código**.

### 5.6 Varias colas, tareas periódicas y el patrón completo

- **Colas y routing**: una aplicación puede tener varias colas con sus propios workers, por ejemplo una cola `llm` para las tareas lentas y caras y otra `rapidas` para emails y avisos. Así las lentas **no bloquean** a las rápidas, y la concurrencia de la cola `llm` limita cuánto le llega al proveedor.
- **Beat**: envía tareas según un horario (cada día a las 8:00, o cada 30 s). Solo dispara: si no hay workers, se acumulan. Y debe haber **un único beat**: con dos, cada tarea se envía dos veces.
- **El patrón API + cola**: la API (FastAPI) encola con `.delay()` y responde `202 + id`; otro endpoint consulta con `AsyncResult(id)` el estado en el result backend (STARTED… y más tarde SUCCESS con el resultado). **4 minutos de trabajo, 50 ms de respuesta.**

---

## 6. Robustez y escalado

### 6.1 Cuándo confirma el worker: ack temprano o tardío

¿Qué pasa si un worker **muere** a mitad de una tarea? Depende de cuándo mandó el ack:

| | Cuándo confirma | Si el worker muere | Pro | Contra |
|---|---|---|---|---|
| **Ack temprano** (por defecto en Celery) | Al recibir, antes de ejecutar | El mensaje ya se borró: **tarea perdida** | Nunca se ejecuta dos veces | Puede quedar sin hacer |
| **Ack tardío** (`acks_late=True`) | Al terminar | Redis la **re-entrega** a otro worker | Ninguna tarea se pierde | Puede ejecutarse **dos veces** |

> **Ack temprano: puede perderse · Ack tardío: puede repetirse.**

Con ack tardío, Redis espera un tiempo (el **visibility timeout**, 1 hora por defecto; 20 s en la demo) antes de re-entregar. Tiene tres riesgos, y los tres acaban en repetir: **efectos dobles** (el worker envía un email y muere antes del ack: sale dos veces), **tareas largas** (si duran más que el visibility timeout, se re-entregan mientras siguen vivas) y **mensajes venenosos** (una tarea que siempre tumba su proceso se re-encola sin fin).

En el Ejemplo 4 de clase se mata un worker a mitad de lote: con ack temprano, 56 de 60 (4 perdidas); con `acks_late`, 60 de 60, pero 4 ejecutadas dos veces.

### 6.2 Garantías de entrega e idempotencia

- **Como mucho una vez** (ack temprano): nunca se repite, puede perderse. Para avisos y métricas.
- **Al menos una vez** (ack tardío): nunca se pierde, puede repetirse. La mayoría de procesos de negocio.
- **Exactamente una vez**: el broker no lo da. En la práctica es **al menos una vez + tareas idempotentes**. Para cobros, altas y registros contables.

Una tarea es **idempotente** si ejecutarla dos veces deja **el mismo resultado** que ejecutarla una. Insertar una fila no lo es (dos filas); **insertar o actualizar si ya existe** (*upsert*) sí (una fila). Técnicas, de más simple a más elaborada: hacer upsert por un ID único (número de factura); si no lo hay, crearlo con la huella (hash) del contenido; y si la acción es irreversible (un email, un cobro), anotarla al hacerla y comprobar antes de repetir.

Es justo lo que hace `POST /facturas` de la API: **201 la primera vez, 200 la segunda**, sin duplicar. Esa es la pieza que permite relanzar sin miedo tanto en Prefect como en Celery.

### 6.3 Reintentos y límites de ritmo en Celery

- **Reintentos automáticos** en el decorador (`autoretry_for`, `retry_backoff`) o **manuales** desde el código (`self.retry(countdown=...)`). Cada reintento es **un mensaje nuevo**: lo puede atender otro worker.
- **`rate_limit`** (por ejemplo `"30/m"`) limita cuántas tareas de un tipo se ejecutan por intervalo, para no provocar errores 429. Pero es **por worker**: 5 workers a 30/m son 150/m al proveedor. Para un límite global, una cola dedicada atendida por un solo worker. Y respetar la cabecera `Retry-After` del proveedor. **Más workers = más 429**: reintentar sin control lo agrava.

### 6.4 Canvas: componer tareas en Celery

Celery también sabe encadenar tareas, usando su **firma** (`tarea.s(...)`, que describe la llamada sin ejecutarla):

- **chain**: en serie, el resultado de una entra en la siguiente (`a | b | c`).
- **group**: en paralelo, devuelve la lista de resultados.
- **chord**: un group + una tarea final que recibe **todos** los resultados. Es el fan-out + fan-in. Si falla una tarea del grupo, la final no se ejecuta.

Son los nodos y aristas de un DAG… pero **montados a mano**.

### 6.5 Prefect y Celery: dos niveles

| | Prefect | Celery |
|---|---|---|
| Nivel | Orquestación de pipelines | Cola de tareas, de bajo nivel |
| Unidad | Pipeline con dependencias | Tarea suelta |
| Disparo | Horario, evento o manual | Petición de una aplicación |
| Arranque | Segundos | Milisegundos |
| Volumen | Decenas de flows por minuto | Cientos de tareas por segundo |
| Visibilidad | Grafo, estados y artifacts | Lista de tareas |
| Caché y reanudación | Incluidas | A mano |

Y una tercera capa por debajo: el **broker** (Redis), que solo transporta mensajes y no sabe qué es una tarea. De más a menos conocimiento del proceso: **orquestador (Prefect) → cola de tareas (Celery) → broker (Redis)**.

La **arquitectura de referencia** los combina en dos carriles: **en línea** (usuario → API → cola Celery → workers, respuesta inmediata) y **por lotes** (horario o evento → Prefect → tasks, el pipeline nocturno). Los dos comparten el limitador hacia la API del LLM y la **API de negocio**, que pone las reglas y la idempotencia en un solo sitio.

### 6.6 De la demo a producción

La demo toma atajos que en producción hay que cerrar: Prefect con SQLite y sin contraseña → PostgreSQL y autenticación; Redis sin persistencia → persistencia o RabbitMQ; Flower abierto → con login y métricas en Prometheus y Grafana; caché en disco local → almacenamiento compartido (S3); `visibility_timeout` de demo → ajustado a la tarea más larga.

---

## 7. Los ejercicios de la sesión

Los dos ejercicios usan **el mismo entorno**: `practicas/ebis-pipelines/` (un único Docker Compose) y `practicas/ebis-facturas/` (la API de negocio, idéntica a la de la sesión 1). Las dos carpetas tienen que quedarse **al mismo nivel**, porque el servicio `api` se construye desde `../ebis-facturas`.

Los siete servicios:

| Servicio | Dirección | Para qué |
|---|---|---|
| `prefect-server` | http://localhost:4200 | API e interfaz de Prefect |
| `api` | http://localhost:8000/docs | EBIS Facturas API |
| `lab` | — | Contenedor donde se ejecuta el código (`./scripts/lab.sh …`) |
| `redis` | puerto 6379 | Broker y resultados de Celery, y contadores del LLM |
| `worker` | — | Workers de Celery |
| `flower` | http://localhost:5555 | Monitor de Celery |
| `tablero` | http://localhost:8090 | Tablero visual: una casilla por tarea |

Todo se ejecuta **dentro de contenedores**: no hace falta instalar Python ni Prefect en tu equipo. `./scripts/lab.sh <comando>` lanza el comando dentro de `lab`. Como en la sesión 1, **dentro de Docker no se usa `localhost`** sino el nombre del servicio (`prefect-server`, `api`). Hace falta una clave de OpenAI (o de OpenRouter) en el `.env`; el ejercicio 2 hace unas cincuenta llamadas a un modelo pequeño (céntimos). Si el entorno de la sesión 1 está en marcha, hay que pararlo antes: también usa el puerto 8000.

Hay una trampa útil para las demos: `lab/llm.py` puede **inyectar fallos antes de llamar a OpenAI** (`./scripts/caos.sh on` = 30 % de errores 503), así que los fallos de prueba no gastan tokens.

### 7.1 Ejercicio 2 · Desplegar Prefect y orquestar un lote de facturas

Se construye **tú mismo** el pipeline del tutorial. Solo se editan dos ficheros: `lab/flows/mi_lote.py` y `lab/flows/mi_deployment.py` (la solución está en `lab/solucion/`). Las cinco tasks (`leer_lote`, `extraer_factura`, `validar`, `registrar`, `informe`) ya están escritas: el trabajo es **el flow que las une**, en tres huecos.

| Parte | Qué haces | Qué deberías ver |
|---|---|---|
| **1 · Desplegar** | `.env` con la clave, `docker compose up -d --build`, abrir Prefect, comprobar `PREFECT_API_URL` y ejecutar `e1_ventas.py` en serie y en paralelo | Unos 16 s en serie y 9 s en paralelo; mismo grafo, distinta forma |
| **2 · El pipeline con `.map()`** | Cinco líneas: `leer_lote` → `extraer.map` → `validar.map` → `registrar.map` → `informe` | 32 task runs con 10 facturas; artifacts `mi-lote` y `mi-lote-resumen` |
| **3 · Reintentos** | Con `caos.sh on`, ver que falla; añadir `extraer.with_options(retries=…, retry_delay_seconds=exponential_backoff(…))` y lanzar con `--reintentos 4` | Completed, con más peticiones al modelo que facturas |
| **4 · Caché** | `if cache: extraer = extraer.with_options(cache_policy=INPUTS + TASK_SOURCE, …)`; parar la API, lanzar con `--cache`, arrancarla y relanzar; luego `--cambiar 1` | 0 peticiones al relanzar; 1 con `--cambiar 1` |
| **5 · Deployment** | `mi_lote.serve(name="nocturno", schedules=[Cron("0 2 * * *", …)], parameters={"n": 5, "reintentos": 3})`; lanzarlo con *Custom run* y `n=3` | Horario a las 02:00 y un run de 11 task runs (1 + 3 + 3 + 3 + 1) |

Tres cosas que conviene entender, más que copiar:

1. **Por qué no hace falta dibujar el grafo.** `validar.map(facturas)` recibe la lista de futures de las extracciones, y eso ya son las flechas. Cada validación depende solo de su extracción: la tercera factura se valida en cuanto termina su extracción, sin esperar al resto. El `.result()` del final espera a todas porque el informe las necesita juntas (**fan-in**).
2. **Por qué el lote se puede relanzar sin miedo.** Por dos piezas que se complementan: la **caché** evita volver a pagar las extracciones y la **idempotencia** de `POST /facturas` evita duplicar registros (las cuenta como «ya existían»).
3. **Por qué hace falta un proceso `serve` encendido.** El servidor solo programa; si nadie recoge el run, no se ejecuta nada.

Qué decide las reglas (de `ebis-facturas/src/ebis_facturas_api/reglas.py`): se **rechaza** si falta el CIF, si el CIF tiene mal formato o si base + IVA no da el total; si no, se **revisa** si el total es de 1.000 € o más, y si no, **OK**. El generador del lote (`lab/comun.py`) está hecho para que salgan de todos los tipos: cada 9.ª factura no trae CIF, cada 13.ª tiene un total que no cuadra y algunas pasan de 1.000 €. Con 10 facturas, el enunciado espera algo como `{'OK': 4, 'revisar': 5, 'rechazar': 1}` (la F-2026-1009 se rechaza por no traer CIF).

### 7.2 Ejercicio 3 · Repartir un lote con una cola de Celery

Usa la otra mitad del entorno. Aquí **no se escribe código**: se lanzan comandos y se observa. Las tareas (`procesar`) solo simulan procesar una factura (esperan unos segundos) y pintan una casilla en el tablero del color del worker que la hizo: **no llaman al modelo y no gastan tokens**.

Las tres herramientas: `lab/cola/tareas.py` (la aplicación Celery), `lab/scripts/lanzar.py` (el productor: encola N tareas, o un chord con `--chord`) y `scripts/workers.sh N [procesos] [late]` (arranca N workers).

| Parte | Qué haces | Qué deberías ver |
|---|---|---|
| **1 · Escalar** | 30 tareas de 1 s con 1 worker y luego con 3 | De unos 30 s a unos 10 s, sin tocar el productor ni las tareas; 3 colores y 3 workers en Flower |
| **2 · Un worker se cae** | 3 workers con 2 procesos, 30 tareas de 3 s y `docker kill ebis-s2-worker-2`; primero con ack temprano y después con `late` | Ack temprano: 28 de 30 y 2 **perdidas**. Ack tardío: las 2 se quedan quietas unos 20 s y otro worker las repinta con **×2** (30 de 30) |
| **3 · Un chord** | `lanzar.py 30 --chord` con 3 workers | Al pintarse la última casilla aparece el recuadro *Informe (chord)* con 30 facturas, una sola vez |

Lo que hay que sacar de cada parte:

1. **Escalar una cola es añadir consumidores.** El productor solo escribe mensajes en Redis y vuelve al instante.
2. **¿Por qué se pierden exactamente dos?** El worker tenía dos procesos, y cada uno ya había confirmado (ack temprano) la tarea que estaba haciendo: Redis las había borrado. Con ack tardío nada se pierde, pero algo puede repetirse. **Esa marca ×2 es el precio de no perder nada**, y por eso las tareas tienen que ser idempotentes.
3. **El chord es el mismo fan-out + fan-in** del `.map()` y el informe del ejercicio 2, pero con una cola y sin un grafo visible.

Para terminar: `./scripts/workers.sh 1` (un worker sin `acks_late`) y `docker compose down` (con `-v` borra también los datos).

---

## Idea clave

> **Un LLM en producción es lento, falla y se paga. El orquestador (Prefect) convierte el proceso en un grafo que se ejecuta en paralelo, se reintenta por pasos y se relanza sin repetir lo hecho; la cola (Celery) reparte el trabajo entre los workers que haga falta y desacopla a quien pide de quien ejecuta. Y la idempotencia es lo que permite repetir sin miedo en los dos.**

---

## Resumen de la sesión

- Un **pipeline** mueve y transforma datos de forma automática y repetible (extraer → transformar → cargar). Con volumen y un LLM de por medio, conviene escribirlo en código.
- Un pipeline es un **DAG**: grafo dirigido y sin ciclos. De ahí salen el orden, el paralelismo por **niveles**, la **ruta crítica** (el mínimo que no bajan más workers) y la capacidad de recuperar un fallo sin rehacerlo todo.
- **Prefect**: funciones con `@flow` y `@task`. El grafo se deduce solo de qué resultado se pasa a qué task. `.submit()` lanza en paralelo, `.map()` crea una task por elemento (fan-out).
- El tutorial añade **reintentos** con espera exponencial, **caché** con `INPUTS + TASK_SOURCE` (relanzar cuesta 0), **artifacts** para el informe, un **deployment** con horario (y un proceso `serve` que lo ejecute) y **automations** que lo disparan por evento.
- **Celery**: productor → cola (Redis) → workers. La API responde al instante con un id; escalar es añadir workers.
- **Ack temprano** puede perder tareas; **ack tardío** puede repetirlas. En la práctica: al menos una vez + **tareas idempotentes** (upsert por número de factura).
- **Rate limit** es por worker; reintentar sin control agrava los 429.
- **Prefect cuando importa el proceso; Celery cuando importa el caudal.** Se combinan, con la API de negocio poniendo las reglas y la idempotencia en un solo sitio.
- **Ejercicio 2**: completar el flow `mi_lote` (map, reintentos, caché) y su deployment. **Ejercicio 3**: escalar workers, matar uno con ack temprano y tardío, y lanzar un chord.
