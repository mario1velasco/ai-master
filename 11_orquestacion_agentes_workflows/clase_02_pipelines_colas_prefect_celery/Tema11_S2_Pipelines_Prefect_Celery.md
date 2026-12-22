<!-- diapositiva 1 -->

# Tema 11: Orquestación de agentes y workflows

Sesión 2 · Pipelines de datos y colas con Prefect y Celery

---

<!-- diapositiva 2 -->

## Contenidos

- Pipelines de datos
- Grafos y DAG
- Prefect: flows y tasks
- Tutorial pipeline Prefect
- Colas con Celery
- Robustez y escalado

---

<!-- diapositiva 3 -->

<!-- transcripcion: img/partes/01_pag_003.md -->
# Pipelines de datos
<!-- /transcripcion -->

---

<!-- diapositiva 4 -->

## De automatizar tareas a diseñar pipelines

**Ejemplo:** cada noche, **10.000 documentos PDF** → extraer datos con un LLM → validar → cargar

| Lo que pide el proceso | Control fino en código |
| --- | --- |
| **Miles de llamadas al modelo**<br>Una detrás de otra son horas | **Paralelismo controlado**<br>Cuántas a la vez, decidido paso a paso |
| **Un fallo a mitad del proceso**<br>Relanzar repite y vuelve a pagar lo ya hecho | **Reanudar desde el fallo**<br>Cada paso guarda su resultado |
| **Relanzar duplica registros**<br>Altas repetidas en el destino | **Idempotencia**<br>Repetir un paso no cambia el resultado |
| **Cambios sin rastro**<br>Quién cambió qué, y cuándo | **Git, revisión y tests**<br>El proceso se versiona como código |

---

<!-- diapositiva 5 -->

## Riesgos en flujos con IA

Un modelo de lenguaje es un servicio externo: **lento**, que **falla** y que se **paga por uso**

| Lento | Falla | Se paga |
| --- | --- | --- |
| | 503 429 | ×2 |
| Segundos por llamada: 1.000 documentos en serie son horas | Errores temporales (503) y límites de ritmo del proveedor (429) | Cada token cuesta: repetir trabajo es pagar dos veces |
| **Paralelismo y colas** | **Reintentos y límites de ritmo** | **Caché y reanudar sin repetir** |

**Casos típicos**

- Extraer datos de miles de documentos cada noche
- Construir un RAG: limpiar y normalizar el texto, calcular embeddings (inferencia) e indexar en una base de datos vectorial
- Un agente que lanza tareas largas en segundo plano
- Un chatbot que responde al instante y procesa después

**El modelo aporta la inteligencia; el pipeline y la cola hacen que funcione todos los días**

---

<!-- diapositiva 6 -->

## Del lienzo al código

El proceso se escribe en **Python**: funciones normales marcadas con un decorador

| | Plataforma visual (iPaaS) | Framework de pipelines |
| --- | --- | --- |
| **Definición** | Nodos conectados en un lienzo | Funciones Python con un decorador |
| **Cambios** | Historial propio de la herramienta | **Control de versiones** y **revisión de código** |
| **Pruebas** | Ejecución manual paso a paso | **Tests automáticos** |
| **Integraciones** | Conectores listos para usar | **Reutilizar librerías** de Python |
| **Volumen** | Limitado por la plataforma | **Paralelismo real** |

> **Cuándo pasar a un framework**
> Cuando necesitamos **control fino** de cada paso: volumen, fallos y comportamiento a medida

> **Qué se pierde**
> Edición visual y conectores listos; hace falta saber programar

---

<!-- diapositiva 7 -->

## ¿Qué es un pipeline de datos?

**Pipeline de datos:** serie de pasos que **mueven y transforman datos** de un origen a un destino, de forma automática y repetible

**Extraer** (leer de las fuentes) → **Transformar** (limpiar, cruzar, calcular) → **Cargar** (guardar en el destino)

**Ejemplo: informe diario de ventas de una tienda online**

<!-- imagen: Pedidos → Limpiar → Unir; Tipos de cambio → Unir; Catálogo → Unir; Unir → Informe de ventas y Carga en el almacén -->

- *extraer*: **Pedidos** · API, **Tipos de cambio** · API, **Catálogo** · CSV
- *transformar*: Limpiar, Unir
- *cargar*: **Informe de ventas**, **Carga en el almacén**

---

<!-- diapositiva 8 -->

## ETL y ELT

| ETL · *Extract, Transform, Load* | ELT · *Extract, Load, Transform* |
| --- | --- |
| Se transforma **antes** de cargar: al destino llegan datos limpios | Se carga en bruto y se transforma **dentro** del almacén de datos (SQL) |
| Extraer → Transformar → Cargar | Extraer → Cargar → Transformar |
| **Uso típico**<br>Datos que hay que estructurar o filtrar antes de guardarlos | **Uso típico**<br>Analítica sobre almacenes de datos en la nube (BigQuery, Snowflake) |
| **Ventaja**<br>El destino solo recibe datos validados | **Ventaja**<br>El dato en bruto queda guardado: se puede volver a transformar |
| **Límite**<br>Cambiar la transformación obliga a reprocesar desde el origen | **Límite**<br>El almacén guarda y procesa todo: más coste de cómputo |

---

<!-- diapositiva 9 -->

## Batch y streaming

| Batch · por lotes | Streaming · flujo continuo |
| --- | --- |
| Se procesa un **conjunto acumulado**, a una hora o cada cierto tiempo | Cada dato se procesa **al llegar**: el resultado está en segundos |
| *los datos se acumulan durante el día* → **Proceso** **cada noche, 02:00** | *cada dato dispara su propio procesamiento* |

| | Batch | Streaming |
| --- | --- | --- |
| **Latencia (tiempo hasta tener el resultado)** | Minutos u horas | Segundos |
| **Complejidad** | Baja | Alta |
| **Coste** | Solo mientras se ejecuta | Siempre activo |
| **Herramienta típica** | Orquestador | Plataforma de eventos |

> **Punto intermedio: micro-batch**
> Lotes pequeños cada pocos minutos

> **Cómo elegir**
> Batch mientras esperar unos minutos sea aceptable

---

<!-- diapositiva 10 -->

## Qué exige un pipeline en producción

| Dependencias | Paralelismo | Reintentos |
| --- | --- | --- |
| Qué tarea va antes de cuál | Varias tareas a la vez, con un máximo | Repetir solo el paso que falló |
| **Estado** | **Reanudar** | **Observabilidad** |
| Qué terminó y qué no | Continuar sin repetir lo ya hecho | Logs, duración y alertas |

> Para resolverlas, el orquestador ve el pipeline como un **grafo de pasos y dependencias**

---

<!-- diapositiva 11 -->

<!-- transcripcion: img/partes/02_pag_011.md -->
# Grafos y DAG
<!-- /transcripcion -->

---

<!-- diapositiva 12 -->

## Grafo: nodos y aristas

**Grafo** · Dirigido · Acíclico · Orden · Niveles · Ruta crítica

**¿Qué tareas hay y cómo se relacionan? → Grafo:** nodos unidos por aristas

<!-- imagen: grafo de seis nodos con las etiquetas «nodo» y «arista» -->

nodo · arista

- **Nodo:** un elemento. Una ciudad, una persona, **una tarea**
- **Arista:** una relación entre dos nodos
- Mapa de carreteras: ciudades unidas por carreteras
- Red de contactos: personas unidas por una relación

| Uso típico | Ventaja | Límite |
| --- | --- | --- |
| Representar relaciones entre elementos | Se puede dibujar y también calcular | Aún no hay sentido ni orden |

---

<!-- diapositiva 13 -->

## Grafo dirigido: dependencias

Grafo · **Dirigido** · Acíclico · Orden · Niveles · Ruta crítica

**¿Quién necesita a quién?** → A → B: **«B necesita que A haya terminado»**

<!-- imagen: grafo dirigido del informe de ventas: A → D → E; B → E; C → E; E → F y G -->

A · pedidos · D · limpiar · F · informe · B · cambios · E · unir · G · cargar · C · catálogo

> **Upstream**
> A es *upstream* de D: debe terminar antes

> **Downstream**
> D es *downstream* de A: depende de ella

| Uso típico | Ventaja | Límite |
| --- | --- | --- |
| Tareas con dependencias entre sí | Expresa el orden obligatorio y nada más | Todavía puede contener ciclos |

---

<!-- diapositiva 14 -->

## Acíclico: sin vueltas atrás

Grafo · Dirigido · **Acíclico** · Orden · Niveles · Ruta crítica

**¿Puede empezar alguna tarea?** → Solo si **no hay ciclos**

<!-- imagen: el mismo grafo dos veces, sin ciclos (verde) y con una flecha de E a A (rojo) -->

| Dirigido y sin ciclos: **DAG** | Con un ciclo: **no ejecutable** |
| --- | --- |
| A D F B E G C | A D F B E G C<br>E →A: vuelta al punto de partida |

- **Ciclo:** siguiendo las flechas se vuelve al punto de partida
- Si A necesita E y E necesita A, **ninguna tarea puede empezar**
- Por eso un workflow **no admite ciclos**: esté donde esté el bucle, sus tareas se esperan entre sí y el pipeline **nunca termina**
- **DAG** (*Directed Acyclic Graph*): grafo **dirigido** y **sin ciclos**

---

<!-- diapositiva 15 -->

## Orden topológico

Grafo · Dirigido · Acíclico · **Orden** · Niveles · Ruta crítica

**¿En qué orden las lanzo?** → **Orden topológico:** cada tarea después de todas las que necesita

<!-- imagen: grafo A, B, C → D, E → F, G -->

A D F B E G C

| | | | | | | | |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **Orden válido 1** | A | B | C | D | E | F | G |
| **Orden válido 2** | C | A | D | B | E | G | F |

**Pipeline = DAG** → **Existe un orden topológico** → **El orquestador sabe qué lanzar**

**Cómo se calcula**

1. Tomar las tareas sin dependencias pendientes
2. Ejecutarlas
3. Quitar sus flechas del grafo
4. Repetir hasta que no queden tareas

---

<!-- diapositiva 16 -->

## Niveles: qué puede ejecutarse a la vez

Grafo · Dirigido · Acíclico · Orden · **Niveles** · Ruta crítica

**¿Qué puedo paralelizar?** → Las tareas de un **mismo nivel**

| Nivel 0 | Nivel 1 | Nivel 2 | Nivel 3 |
| --- | --- | --- | --- |
| A · pedidos<br>B · cambios<br>C · catálogo | D · limpiar | E · unir | F · informe<br>G · cargar |
| 3 tareas a la vez | 1 tarea a la vez | 1 tarea a la vez | 2 tareas a la vez |

- **Nivel 0:** tareas sin dependencias
- Las tareas de un mismo nivel pueden ir **en paralelo**

**{A, B, C} → {D} → {E} → {F, G}**

**Orden** → **Agrupar por niveles** → **Lanzar a la vez cada nivel**

> **Límite**
> El nivel más ancho marca cuántos *workers* (procesos que ejecutan tareas) se aprovechan: aquí, 3

---

<!-- diapositiva 17 -->

## Ruta crítica: dónde merece la pena optimizar

Grafo · Dirigido · Acíclico · Orden · Niveles · **Ruta crítica**

**¿Dónde merece la pena optimizar?** → En la **ruta crítica**: el camino de mayor duración

<!-- imagen: grafo con la duración de cada tarea (A, B, C → … → E → F, G); la ruta A → D → E → G resaltada -->

A · 3 min · D · 2 min · F · 1 min · B · 3 min · E · 2 min · G · 2 min · C · 3 min

- **Más workers no bajan de 9 min**
- **Optimizar A, D, E o G: baja el total**
- **Optimizar B, C o F: no cambia nada**

| | | | | | | | | |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **En serie** | A | B | C | D | E | F | G | 16 min |
| **En paralelo** | A | D | E | G | | | | **9 min** = A → D → E → G |
| | B | | | F | | | | |
| | C | | | | | | | |

---

<!-- diapositiva 18 -->

## Lo que el DAG da al orquestador

<!-- imagen: grafo con A, B y C completadas (verde), D fallida (rojo) y E, F y G sin ejecutar (discontinuas) -->

A · pedidos · D · limpiar · F · informe · B · cambios · E · unir · G · cargar · C · catálogo

Completada · Fallida · No ejecutada

- **Fallo localizado**
  Falla D: paran E, F y G; B y C terminan
- **Reintento por nodo**
  Se repite D, no el pipeline entero
- **Reanudar**
  Al relanzar, lo terminado no se repite
- **Trazabilidad**
  De dónde viene cada dato (linaje)

**El grafo es la información que permite recuperar un fallo sin rehacerlo todo**

---

<!-- diapositiva 19 -->

## DAG estático y DAG dinámico

| DAG estático | DAG dinámico |
| --- | --- |
| El grafo se declara completo **antes** de ejecutar | El grafo se construye **mientras** se ejecuta, según los datos |
| origen → tarea 1 / tarea 2 / tarea 3 → reunir<br>*siempre 3 tareas* | origen → (fan-out) tarea 1 / … / tarea N → (fan-in) reunir<br>*tantas tareas como elementos* |
| **Ventaja**<br>Se conoce y se revisa antes de lanzarlo | **Ventaja**<br>Una tarea por cada fichero recibido, sean 3 o 300 |
| **Límite**<br>No se adapta a datos de tamaño variable | **Límite**<br>El grafo completo solo se conoce al terminar |
| **Fan-out:** una tarea se reparte en N tareas en paralelo | **Fan-in:** los N resultados se reúnen en una sola tarea |

---

<!-- diapositiva 20 -->

## El mismo DAG en Airflow y en Prefect

### Apache Airflow

El DAG se **declara** de forma explícita
`a >> b`: b se ejecuta después de a

```python
# dag_ventas.py
with DAG("informe_ventas",
         schedule="@daily"):
    a = PythonOperator(...)
    b = PythonOperator(...)
    c = PythonOperator(...)
    [a, b, c] >> unir >> informe
```

**Grafo declarado antes de ejecutar**

### Prefect

Python normal: el grafo se **deduce** de qué resultado se pasa a qué función

```python
# flow.py
# dentro de una función @flow
a = extraer("pedidos")
b = extraer("cambios")
c = extraer("catalogo")
d = limpiar(a)
e = unir(d, b, c)
```

**Grafo construido al ejecutar**

---

<!-- diapositiva 21 -->

## Herramientas de orquestación de pipelines

| Apache Airflow | Dagster | Prefect | Temporal |
| --- | --- | --- | --- |
| **El más extendido** | **Activos de datos** | **Python puro** | **Ejecución duradera** |
| • DAG declarado<br>• Orientado a horarios<br>• Ecosistema muy amplio | • Declara qué datos existen<br>• Linaje integrado<br>• Orientado a analítica | • DAG dinámico<br>• Servidor ligero<br>• Instalación en un minuto | • Procesos de días o semanas<br>• Estado persistente<br>• Varios lenguajes |
| Autoalojable | Autoalojable · nube de pago | Autoalojable · nube de pago | Autoalojable · nube de pago |
| | | **La usamos hoy** | |

---

<!-- diapositiva 22 -->

<!-- transcripcion: img/partes/03_pag_022.md -->
# Prefect: flows y tasks
<!-- /transcripcion -->

---

<!-- diapositiva 23 -->

## ¿Qué es Prefect?

**Prefect:** orquestador de pipelines en Python. Funciones normales con los decoradores `@flow` y `@task`

- **SDK:** la librería con la que se escribe el pipeline
- **Servidor:** API + interfaz web; **autoalojable** y gratuito
- **Prefect Cloud** (de pago): el mismo servidor, gestionado y con usuarios y permisos

<!-- imagen: panel Dashboard del servidor de Prefect -->

*Panel del servidor: ejecuciones del último día*

> **Qué aporta frente a un script con cron**
> Reintentos, caché, paralelismo, historial e interfaz

---

<!-- diapositiva 24 -->

## Primer arranque: la interfaz de Prefect

<!-- imagen: interfaz de Prefect con el menú lateral numerado del 1 al 8 y dos ejecuciones en la lista de Runs -->

1. **Dashboard:** resumen del día
2. **Runs:** cada ejecución y su estado
3. **Flows:** pipelines conocidos
4. **Deployments:** flows lanzables a distancia
5. **Work Pools:** dónde se ejecutan
6. **Automations:** reacciones a eventos
7. **Event Feed:** todo lo que ocurre
8. **Concurrency:** límites globales

*Arriba, el Dashboard; abajo, dos ejecuciones en la lista de Runs*

---

<!-- diapositiva 25 -->

## Arquitectura de Prefect

Prefect **orquesta** desde su servidor; **el código corre en otras máquinas**

<!-- imagen: el servidor de Prefect envía «qué ejecutar y cuándo» a las máquinas donde corre el código, que le devuelven estados y logs -->

| Servidor de Prefect (o Prefect Cloud) | | Donde corre el código |
| --- | --- | --- |
| **Prefect**<br>el orquestador<br>metadatos · agenda · interfaz | ← estados · logs<br>qué ejecutar y cuándo → | **Portátil** `@flow` · **Servidor** `@flow` · **Nube** `@flow` |

| El código informa | Prefect guarda y ordena | Prefect no ve tus datos |
| --- | --- | --- |
| **Estados y logs** de cada ejecución | Metadatos, interfaz y ejecuciones programadas | Solo recibe metadatos de la ejecución |

---

<!-- diapositiva 26 -->

## Flow: la función que orquesta

```python
# flows/e1_ventas.py
from prefect import flow, task

@flow(name="informe-ventas", log_prints=True)
def informe_ventas(paralelo: bool = False):
    inicio = time.perf_counter()
    a = extraer(fuente="pedidos", segundos=3)
    …
    print(f"{f} · cargadas {g} filas · …")

informe_ventas(paralelo=True)
```

<!-- imagen: vista de un flow run en la interfaz de Prefect -->

*Un flow run: nombre, estado, duración y tareas*

- `@flow`
  Convierte una función en un **pipeline observable**; cada llamada es un **flow run**
- `log_prints=True`
  Cada `print` aparece como log en la interfaz

> **Parámetros con tipo:** `paralelo: bool`
> Prefect **valida** el valor antes de empezar y genera el **formulario** para lanzarlo desde la interfaz

---

<!-- diapositiva 27 -->

## Task: la unidad de trabajo

`@task` marca un **paso** del flow: la unidad de **reintento**, de **caché** y de **observación**

`@flow · informe_ventas`: `@task` **extraer** → `@task` **limpiar** → `@task` **unir** → `@task` **informe**

```python
# flows/e1_ventas.py
@task
def limpiar(pedidos: dict) -> dict:
    time.sleep(2)
    return {**pedidos, "filas": …}
```

**Task:** un paso que Prefect **orquesta y monitoriza** · **Función normal:** solo para tener el código **ordenado**

> **Criterio**
> Una task por cada operación que puede **fallar o tardar** por separado: una llamada a una API, una consulta

| Uso típico | Ventaja | Límite |
| --- | --- | --- |
| Llamadas a servicios externos y pasos costosos | Cada paso se reintenta, se cachea y se mide por separado | Demasiadas tasks diminutas añaden sobrecarga |

---

<!-- diapositiva 28 -->

## Estados de una ejecución

<!-- imagen: diagrama de estados: Scheduled → Running → Completed; Scheduled → Cached (resultado en caché); Running → Failed → Running (reintento) -->

Scheduled → Running → Completed · *resultado en caché* · *reintento* · Cached · Failed

| Scheduled | Running | Completed |
| --- | --- | --- |
| Programada para más tarde | En ejecución | Terminó correctamente |
| **Failed** | **Cached** | **Hay más estados** |
| Lanzó una excepción | Resultado recuperado sin ejecutar | Pending, Retrying, Crashed, Cancelled… |

---

<!-- diapositiva 29 -->

## Procesos e hilos

- **Proceso**
  Un programa en ejecución, con su propia memoria
- **Hilo**
  Una línea de ejecución dentro de un proceso; los hilos de un proceso comparten su memoria

| 1 proceso con 3 hilos | 3 procesos |
| --- | --- |
| **Proceso**: Memoria (compartida) ↔ hilo 1 · hilo 2 · hilo 3 | **Proceso 1**: Memoria ↔ hilo · **Proceso 2**: Memoria ↔ hilo · **Proceso 3**: Memoria ↔ hilo |
| *los 3 hilos leen y escriben la misma memoria* | *cada proceso tiene su memoria: están aislados* |

| Hilos | Procesos | Regla práctica |
| --- | --- | --- |
| Ligeros; ideales cuando la tarea **espera** (red, la API de un modelo) | Aislados; aprovechan varios núcleos de la CPU para **calcular** | Esperar → hilos<br>Calcular → procesos |

---

<!-- diapositiva 30 -->

## Ejecución concurrente: .submit() y futures

### Secuencial

`tarea(x)`: ejecuta y **espera**

```python
# flows/e1_ventas.py
a = extraer(fuente="pedidos", segundos=3)
b = extraer(fuente="cambios", segundos=3)
c = extraer(fuente="catalogo", segundos=3)
datos = a           # a ya es el valor
```

a b c 9 s

### Concurrente

`tarea.submit(x)`: lanza y devuelve un **future** al instante

```python
# flows/e1_ventas.py
a = extraer.submit(fuente="pedidos", segundos=3)
b = extraer.submit(fuente="cambios", segundos=3)
c = extraer.submit(fuente="catalogo", segundos=3)
datos = a.result()  # espera y devuelve el valor
```

a b c 3 s

> **Future:** referencia a un resultado que aún no existe; `.result()` espera y lo devuelve

> **Prefect usa hilos por defecto**
> Del proceso que ejecuta el flow, no del servidor. Ideales para esperar a una API

> **Resolver los futures finales**
> Llamar a `.result()` o `.wait()` antes de salir del flow

---

<!-- diapositiva 31 -->

## Dependencias: cómo construye Prefect el DAG

`task2.submit(task1)` crea una **dependencia**: el **return** de task1 es el **input** de task2
Pasar un **future** = **dibujar una arista**

```python
# flows/e1_ventas.py
a = extraer.submit(fuente="pedidos", segundos=3)
b = extraer.submit(fuente="cambios", segundos=3)
c = extraer.submit(fuente="catalogo", segundos=3)
d = limpiar.submit(a)       # arista a → d
e = unir.submit(d, b, c)    # d, b, c → e
f = informe.submit(e)
g = cargar.submit(e)
```

<!-- imagen: el grafo resultante: a → d → e; b → e; c → e; e → f y g -->

a · extraer · d · limpiar · f · informe · b · extraer · e · unir · g · cargar · c · extraer

| El grafo no se declara | Es dinámico |
| --- | --- |
| Se **deduce** de las llamadas, en tiempo de ejecución | Un `if` o un `for` de Python cambian el grafo |

---

<!-- diapositiva 32 -->

## .map(): una task por elemento

`tarea.map(lista)` crea **una task run por cada elemento** y devuelve una lista de futures

```python
# flow.py
fuentes = ["pedidos", "cambios", "catalogo"]
datos = extraer.map(fuentes, segundos=3)
```

| .map() | Qué hace |
| --- | --- |
| **Recibe** | Una lista de valores |
| **Hace** | Lanza una task run por elemento, todas a la vez |
| **Devuelve** | Una lista de futures, en el mismo orden que la lista |

lista → extraer [0] / extraer [1] / … / extraer [N-1] → reunir

*1 →N →1: tantas tareas como elementos*

- **Fan-out dinámico:** el número de tareas lo deciden los datos
- Encadenar `.map()` mantiene la relación elemento a elemento

> **10.000 elementos = 10.000 tasks**
> Limitar cuántas se ejecutan a la vez o procesar por lotes

---

<!-- diapositiva 33 -->

## Ejemplo 1: el DAG que se dibuja solo

Informe de ventas con tres fuentes: el mismo flow **en serie y en paralelo**, comparando el grafo y el tiempo

| 01 | 02 | 03 | 04 |
| --- | --- | --- | --- |
| **Versión en serie** | **Cambiar a `.submit()`** | **Ejecutar de nuevo** | **Comparar** |
| Parámetro `paralelo=False`: 16 s | Las mismas llamadas, ahora devuelven futures | Con `paralelo=True`; el run guarda el parámetro | Grafo y duración de las dos ejecuciones |

<!-- imagen: los dos flow runs en la interfaz de Prefect -->

*En serie: una tarea detrás de otra (17 s con el arranque)* · *En paralelo: niveles y ruta crítica (10 s con el arranque)*

> **Resultado**
> Mismo código de negocio, **16 s → 9 s**; el grafo muestra niveles y ruta crítica

---

<!-- diapositiva 34 -->

# Tutorial pipeline Prefect

---

<!-- diapositiva 35 -->

## Procesamiento en lote de facturas

Cada noche llegan **40 facturas** en texto libre; por la mañana deben estar registradas

| | Extraer con LLM | Validar · API | Registrar · API | |
| --- | --- | --- | --- | --- |
| | factura 1 | factura 1 | factura 1 | |
| **Leer lote**<br>40 textos | … | … | … | **Informe**<br>tabla y resumen |
| | factura 40 | factura 40 | factura 40 | |

*una task por factura, en paralelo (fan-out) · el informe las reúne (fan-in)*

| En paralelo | Tolerante a fallos | Relanzable sin coste |
| --- | --- | --- |
| Varias facturas a la vez, con un máximo | La API del LLM puede fallar: el lote termina igual | Repetir el lote no vuelve a pagar tokens |

---

<!-- diapositiva 36 -->

## 01-02 · Leer el lote y extraer con .map()

```python
# flows/lote_facturas.py
@task
def leer_lote(n: int, cambiar: int) -> list[str]:
    return generar_lote(n, cambiar)    # lista de textos

@task
def extraer_factura(texto: str) -> dict:
    return llm.extraer(texto)    # si falla, lanza ErrorLLM

# en el flow
textos = leer_lote(n, cambiar)
facturas = extraer.map(textos)    # una task run por factura
```

- `extraer.map(textos)`: una task run **por factura**, en paralelo
- Si el modelo falla, la task lanza una excepción: queda en **Failed** y se podrá reintentar

**Texto libre**

*FACTURA F-2026-1001 · Papelería Central SL · CIF B87654321 · Fecha 02/11/2026 · Base 111,34 € · IVA 4,45 € · Total 115,79 €*

↓ **Salida estructurada: el esquema obliga al modelo a devolver estos campos** ↓

```json
// JSON con campos fijos
{ "numero": "F-2026-1001",
  "proveedor": "Papelería Central SL",
  "cif": "B87654321",
  "fecha": "02/11/2026",
  "base": 111.34, "iva": 4.45,
  "total": 115.79 }
```

> Campos fijos: el paso siguiente sabe qué recibe

---

<!-- diapositiva 37 -->

## 03-04 · Validar y registrar con la API

```python
# flows/lote_facturas.py
import httpx

@task(task_run_name="validar-{factura[numero]}")
def validar(factura: dict) -> dict:
    r = httpx.post(f"{API_URL}/facturas/validar", json=factura, …)
    v = r.json()
    return {**factura, "estado": v["estado_sugerido"], …}

@task(task_run_name="registrar-{factura[numero]}")
def registrar(factura: dict) -> str:
    r = httpx.post(f"{API_URL}/facturas", json=datos, …)
    return "nueva" if r.status_code == 201 else "ya existía"

# en el flow
validadas = validar.map(facturas)
altas = registrar.map(validadas)
```

<!-- imagen: el grafo del lote en la interfaz de Prefect -->

*El grafo del lote: 40 ramas en paralelo*

| `POST /facturas/validar` | `POST /facturas` |
| --- | --- |
| Estado sugerido: OK, revisar o rechazar | **201** nueva, **200** si ya existía |

> **Las reglas viven en la API**
> El pipeline solo las invoca; se prueban por separado

> **Sin duplicados**
> Registrar dos veces la misma factura **no la duplica**

---

<!-- diapositiva 38 -->

## Reintentos

`retries=4`: hasta cuatro intentos más si la task lanza una excepción

intento 1 (falla: 503) → espera 1 s → intento 2 (falla: 503) → espera 2 s → intento 3 (correcto) → Completed

```python
# flows/lote_facturas.py
from prefect import flow, task
from prefect.tasks import exponential_backoff

@task
def extraer(factura):
    pass  # dummy: aquí iría la llamada al modelo

@flow
def lote_facturas(facturas, reintentos=4):
    extraer_con_reintentos = extraer.with_options(
        retries=reintentos,
        retry_delay_seconds=exponential_backoff(
            backoff_factor=1))  # 1, 2, 4, 8 s

    for f in facturas:
        extraer_con_reintentos(f)
```

- **Espera:** fija (2) o **exponencial** (1, 2, 4, 8 s)
- `with_options(...)`
  Copia de la task con otras opciones (reintentos, caché), sin tocar su código

> **Cuándo reintentar**
> Solo errores **transitorios** y solo tareas **repetibles**

---

<!-- diapositiva 39 -->

## Ejemplo 2: gestión de errores durante el proceso

La API del modelo falla **una de cada tres llamadas** y el lote tiene que terminar igualmente

| 01 | 02 | 03 | 04 |
| --- | --- | --- | --- |
| **Abrir el panel** | **Inyectar fallos** | **Sin reintentos** | **Con `retries`** |
| Peticiones al modelo, en una terminal | El 30 % devuelve 503 antes de llegar a OpenAI | El flow termina en Failed | Espera exponencial; relanzar |

<!-- imagen: panel de peticiones en la terminal y los dos flow runs en la interfaz de Prefect -->

*Panel: OK en verde, 5xx en rojo* · *Sin reintentos: Failed* · *Con 4 reintentos: Completed*

> **Resultado**
> Sin reintentos fallan **12 de 40**; con 4 reintentos, **40 de 40** (63 peticiones)

---

<!-- diapositiva 40 -->

## Caché de resultados (1/2): cómo funciona

Relanzar un lote no debería **repetir ni volver a pagar** lo que ya salió bien

| Sin caché | Con caché |
| --- | --- |
| El resultado de cada task vive en memoria y se pierde al terminar: relanzar repite las 40 extracciones | Se guarda con una clave, en disco o almacenamiento en la nube (S3, GCS): relanzar solo ejecuta lo nuevo |

**Factura F-1012** (texto + código de la task) → **Clave** (hash 306129f9…) → **¿Hay un archivo con esa clave?**

- **Sí: se lee · estado Cached · 0 llamadas**
- **No: se ejecuta y se guarda**

| La clave | La caducidad |
| --- | --- |
| Huella (hash) de los datos que deciden el resultado | Pasado `cache_expiration`, se vuelve a ejecutar |

---

<!-- diapositiva 41 -->

## Caché de resultados (2/2): qué entra en la clave

`cache_policy` decide **qué entra en la clave** y, por tanto, cuándo se reutiliza un resultado

```python
# flows/lote_facturas.py
from datetime import timedelta
from prefect import flow, task
from prefect.cache_policies import INPUTS, TASK_SOURCE

@task
def extraer(factura):
    pass  # dummy: aquí iría la llamada al modelo

@flow
def lote_facturas(facturas):
    extraer_con_cache = extraer.with_options(
        cache_policy=INPUTS + TASK_SOURCE,
        cache_expiration=timedelta(days=1))

    for f in facturas:
        extraer_con_cache(f)
```

| cache_policy | La clave cambia si cambia… |
| --- | --- |
| `INPUTS` | algún argumento |
| `TASK_SOURCE` | el código de la función |

Las políticas se combinan con `+`

> **Política por defecto**
> Suma argumentos, código y **la ejecución**: al relanzar cambia la clave y no se reutiliza nada

> **Nuestra elección: INPUTS + TASK_SOURCE**
> Si cambia el texto de una factura o el código de `extraer()`, se vuelve a extraer

> **Cuándo no usar caché**
> Si el resultado depende del momento: leer la bandeja de entrada, consultar el stock. Mismos argumentos, distinto resultado

---

<!-- diapositiva 42 -->

## Paso a paso: relanzar con coste cero (1/2)

Un paso posterior falla **después de pagar las 40 extracciones**: ¿hay que volver a pagarlas al relanzar?

**01 Activar la caché**
Clave: entradas + código de la task

```bash
# Terminal
$ python flows/lote_facturas.py --cache
```

**02 El lote falla después de pagar**

```bash
# Terminal
$ docker compose stop api
```

- Las **40 extracciones** terminan y se pagan
- `validar` falla: el flow acaba en **Failed**

> **Sin caché**
> Relanzar repite las llamadas al modelo: se paga **dos veces**

<!-- imagen: flow run en Failed en la interfaz de Prefect -->

*Run en Failed: extracciones en verde, validar en rojo*

---

<!-- diapositiva 43 -->

## Paso a paso: relanzar con coste cero (2/2)

Con la API otra vez en marcha, el mismo comando **no vuelve a llamar al modelo**

**03 Relanzar con la API en marcha**

```bash
# Terminal
$ docker compose start api
$ python flows/lote_facturas.py --cache
```

- **0 llamadas** al modelo: todo sale de la caché
- El flow termina en **Completed** en 2 s

<!-- imagen: logs del flow run con las tasks en Cached y el artifact «resumen-lote» con Coste LLM 0.0000 $ -->

*Logs: Cached(type=COMPLETED)* · *Resumen del lote: Coste LLM 0.0000 $*

> **Resultado**
> Relanzar cuesta 0 y un cambio paga solo lo que cambia

---

<!-- diapositiva 44 -->

## 05 · Informe: logs y artifacts

```python
# flows/lote_facturas.py
from prefect.artifacts import (
    create_markdown_artifact, create_table_artifact)

create_table_artifact(
    key="lote-facturas",
    table=[{"número": f["numero"], "estado": f["estado"], …}
           for f in facturas],
    description="Facturas del lote y estado asignado por la API",
)
create_markdown_artifact(key="resumen-lote", markdown=…)
```

<!-- imagen: artifact de tabla en la interfaz de Prefect -->

*Artifact de tabla: las facturas y su estado*

| Logs | Artifact |
| --- | --- |
| `print` o `get_run_logger()` | Resultado legible publicado en la interfaz |

**Tipos de artifact**

| Tabla | Markdown | Progreso | Enlace · Imagen |
| --- | --- | --- | --- |
| `create_table_artifact` | `create_markdown_artifact` | `create_progress_artifact` | Otros tipos disponibles |

---

<!-- diapositiva 45 -->

## Deployments: el flow registrado en el servidor

Un **deployment** guarda en el servidor **qué flow** lanzar, **cuándo** y **con qué parámetros**

```python
# flows/e4_evento.py
from prefect.schedules import Cron
from lote_facturas import lote_facturas

lote_facturas.serve(
    name="nocturno",
    schedules=[Cron("0 2 * * *", timezone="Europe/Madrid")],
    parameters={"n": 10, "reintentos": 3}, …
)
```

- `name`: el nombre. Se lanza como `lote - facturas/nocturno`
- `schedules`: **cuándo**. Cron, intervalo o regla de calendario, con zona horaria
- `parameters`: **con qué argumentos** se llama al flow en cada ejecución

**Nuestro código** (`serve(...)` registra el deployment) → **Servidor** (guarda flow, horario y parámetros) → **A las 02:00** (el servidor crea un flow run) → **Proceso serve** (lo recoge y ejecuta el flow)

«nocturno» no es una task: cada ejecución lanza el **flow completo**, con todas sus tasks

---

<!-- diapositiva 46 -->

## Lanzar un deployment: por horario o a mano

Se lanza **solo, por horario**, o **a mano**, desde la interfaz o desde la terminal

<!-- imagen: ventana «Add Schedule» y botón Run con Quick run y Custom run en la interfaz de Prefect -->

*«+ Schedule»: añadir un horario* · *Botón Run: Quick run o Custom run*

```bash
# Desde la terminal
$ prefect deployment run \
    'lote-facturas/nocturno' \
    --param n=40
```

| Horario en el código | Horario desde la interfaz | A mano |
| --- | --- | --- |
| `schedules=[...]` en `serve`: viaja con el código | «+ Schedule»: cron o intervalo; el interruptor lo pausa | **Quick run**: parámetros por defecto · **Custom run**: otros |

---

<!-- diapositiva 47 -->

## Quién ejecuta: serve o work pool + worker

El **servidor** programa las ejecuciones, pero **no ejecuta código**: lo hace `serve` o un **worker**

<!-- imagen: el servidor con dos opciones de ejecución -->

- **Servidor** (programa los runs y guarda su estado)
  - **Opción A** → **Proceso serve** (siempre encendido en una máquina) → Ejecuta **todos los runs** en ese mismo proceso
  - **Opción B** → **Work pool** (dónde y cómo se ejecuta) ← **Worker** (pregunta si hay trabajo) → contenedor · run 1 / contenedor · run 2 / contenedor · run 3

| | serve | Work pool + worker |
| --- | --- | --- |
| **Puesta en marcha** | `lote_facturas.serve(...)` en el script | `prefect deploy` (desde CI) y arrancar un worker |
| **Aislamiento** | Todos los runs en el mismo entorno | Cada run con su imagen y sus recursos |
| **Escalado** | Limitado por esa máquina | Más workers o infraestructura elástica |
| **Dónde está el código** | En la máquina donde corre `serve` | Se descarga de Git o va en una imagen Docker |
| **Cuándo usarlo** | Para empezar y en equipos pequeños | Cada flow necesita su propio entorno |

---

<!-- diapositiva 48 -->

## Eventos y automations

**Evento** (algo que ha ocurrido) → **Trigger** (qué evento esperamos) → **Acción** (qué hacemos entonces)

**Automation** = trigger + acción

<!-- imagen: una automation en la interfaz de Prefect -->

*Una automation: trigger y acción*

- **Eventos:** un flow terminó, un worker se cayó, **llegó un lote**
- **Eventos propios:** `emit_event(...)` desde cualquier programa

**Acciones disponibles**

- Ejecutar un deployment
- Cancelar un run
- Pausar un schedule
- Enviar una notificación
- Llamar a un webhook

---

<!-- diapositiva 49 -->

## Eventos y automations: de emit_event() a un run

<!-- imagen: diagrama en tres carriles con los pasos numerados del 1 al 4 -->

| | | | |
| --- | --- | --- | --- |
| **Proceso serve()**<br>terminal 1 · ejecuta | **1 · serve()**<br>registra flow y trigger | *pregunta cada pocos segundos: «¿hay trabajo para mí?»* → | **4 · serve()**<br>coge el run y lo ejecuta |
| **Servidor Prefect**<br>orquestador · decide | **guarda**<br>deployment y automation | **3 · automation**<br>el trigger coincide: crea un run | |
| **Script emisor**<br>terminal 2 · avisa | | **2 · emit_event()**<br>avisa: ha llegado un lote | |

```python
# flows/procesar_lote.py · terminal 1
from prefect import flow
from prefect.events import DeploymentEventTrigger

@flow(log_prints=True)
def procesar_lote(facturas: int):
    print(f"Procesando {facturas} facturas")

trigger = DeploymentEventTrigger(
    expect={"ebis.lote.recibido"},
    parameters={"facturas": "{{ event.payload.facturas }}"},
)
# se queda escuchando y preguntando al servidor
procesar_lote.serve(name="lotes", triggers=[trigger])
```

```python
# scripts/emitir_evento.py · terminal 2
from prefect.events import emit_event

emit_event(
    event="ebis.lote.recibido",
    resource={"prefect.resource.id": "ebis.lote.001"},
    payload={"facturas": 10, "origen": "buzón de proveedores"},
)
# el servidor crea un run de procesar_lote/lotes
```

> **Quién decide** (servidor) y **quién ejecuta** (serve) son procesos distintos: solo se hablan por la API

---

<!-- diapositiva 50 -->

## Paso a paso: un deployment reacciona a un evento (1/2)

Arrancar el pipeline **en cuanto llega un lote**, sin esperar a la ejecución programada de las 2:00

**01 Servir el flow con horario y trigger**

```python
# flows/e4_evento.py
from prefect.events import DeploymentEventTrigger

lote_facturas.serve(
    name="nocturno",
    schedules=[Cron("0 2 * * *",
        timezone="Europe/Madrid")],
    triggers=[DeploymentEventTrigger(
        expect={"ebis.lote.recibido"})],
    parameters={"n": 10, "reintentos": 3},
)
```

- `schedules`: cada noche a las 2:00
- `triggers`: espera el evento `ebis.lote.recibido`

**02 Prefect crea la automation**

<!-- imagen: deployment «nocturno» en la interfaz de Prefect -->

*Deployment «nocturno»: horario (Schedules) y trigger (Triggers)*

> **Automation creada al arrancar** · trigger: nuestro evento · acción: ejecutar el deployment `nocturno`

---

<!-- diapositiva 51 -->

## Paso a paso: un deployment reacciona a un evento (2/2)

El evento llega desde fuera de Prefect y **dispara el deployment**

**03 Emitir el evento desde otra terminal**

```bash
# Terminal
$ python scripts/emitir_evento.py
Evento emitido: ebis.lote.recibido
```

**Secuencia en el Event Feed**

1. Evento `ebis.lote.recibido`
2. Automation disparada
3. Acción ejecutada
4. Flow run programado

**04 Arranca un flow run que nadie ha lanzado**

<!-- imagen: Event Feed de Prefect -->

*Event Feed: el evento recibido dispara la automation*

> **Resultado**
> El mismo flow responde a **un horario** y a **un evento**

---

<!-- diapositiva 52 -->

<!-- transcripcion: img/partes/04_pag_052.md -->
# Colas con Celery
<!-- /transcripcion -->

---

<!-- diapositiva 53 -->

## El problema: una petición que tarda demasiado

Un usuario sube **200 facturas** a la API; procesarlas tarda **4 minutos**

<!-- imagen: diagrama de secuencia entre Cliente y API -->

**Cliente** · **API**

- `POST /lotes · 200 facturas`
- procesando… **4 minutos**
- **timeout:** la conexión caduca
- `POST /lotes · reintento`
- el mismo trabajo, **otra vez**

> **La conexión HTTP caduca**
> El cliente deja de esperar antes de que termine

> **El trabajo se duplica**
> El usuario reintenta y se procesa dos veces

> **El servidor queda ocupado**
> Mientras tanto no atiende a nadie más

**Quien pide el trabajo no debería esperar a quien lo ejecuta**

---

<!-- diapositiva 54 -->

## Productor, cola y consumidor

<!-- imagen: Cliente ⇄ Productor → Cola → tres workers -->

**Cliente** (pide el trabajo) → **Productor** (la API: encola) → **Cola** (*mensajes en espera*) → **Worker 1** / **Worker 2** / **Worker 3** (*consumidores*) · `202 + id`

- La API responde al instante: **202 Accepted** + identificador de la tarea
- El cliente **consulta el estado** con ese identificador

| Uso típico | Ventaja | Límite |
| --- | --- | --- |
| Emails, informes, llamadas a un LLM | Respuesta inmediata; la cola absorbe los picos | Resultado diferido y más piezas que operar |

---

<!-- diapositiva 55 -->

## El broker de mensajes

**Broker:** servicio que **guarda los mensajes** hasta que un worker los confirma

<!-- imagen: Productor → Broker → Worker con los pasos 1 entregar, 2 procesar y 3 ack (el worker confirma al broker) -->

**Productor** → **Broker** → 1 entregar → **Worker** · 2 procesar · 3 ack

**Confirmación (ack):** el worker avisa de que el mensaje está atendido y el broker lo borra

| | |
| --- | --- |
| **Redis** | Simple y rápido |
| **RabbitMQ** | Más garantías y enrutado |
| **Amazon SQS** | Servicio gestionado |

**El broker guarda cada mensaje hasta recibir su ack**

---

<!-- diapositiva 56 -->

## ¿Qué es Celery?

**Celery:** cola de tareas distribuida para Python

| Aplicación | Broker | Worker | Result backend |
| --- | --- | --- | --- |
| define las tareas | guarda los mensajes | ejecuta las tareas | estados y resultados |

**Beat** · planificador

*Beat envía tareas a la cola según un horario; el result backend permite consultar cómo terminó cada una*

> **Result backend:** guarda el estado de cada ejecución (`PENDING`, `SUCCESS`, `FAILURE`) y su resultado
> - **Suele ser Redis**: ya hace de broker, responde al instante y los resultados **caducan en 1 día** por defecto (se borran solos)
> - **No es imprescindible**: si queremos **almacenamiento persistente**, los datos de negocio pueden ir en PostgreSQL

**Alternativas**

| RQ | Dramatiq |
| --- | --- |
| Más simple; solo funciona con Redis | Ligera; Redis o RabbitMQ |

---

<!-- diapositiva 57 -->

## Puesta en marcha: servicios de la cola

| Servicio | Puerto | Función |
| --- | --- | --- |
| `redis` | 6379 | Broker (mensajes) y result backend (resultados) |
| `worker` | — | Ejecuta las tareas: `celery -A tareas worker` |
| `flower` | 5555 | Monitor web de la cola |
| `tablero` | 8090 | Tablero visual: una casilla por tarea |

```bash
# Terminal
$ docker compose up -d redis worker flower tablero
```

> **Una imagen para el código**
> `lab`, `worker`, `flower` y `tablero` usan `lab/Dockerfile`; Redis usa `redis:7-alpine`

```python
# cola/tareas.py
from celery import Celery

app = Celery("tareas",
             broker=REDIS_URL,    # mensajes
             backend=REDIS_URL)   # resultados
```

```yaml
# docker-compose.yml
worker:
  working_dir: /lab/cola
  command: celery -A tareas worker -c 1 -E
flower:
  working_dir: /lab/cola
  command: celery -A tareas flower --port=5555 …
  ports: ["5555:5555"]
```

`-A tareas`: el módulo donde está la aplicación · `-c`: procesos · `-E`: emitir eventos

---

<!-- diapositiva 58 -->

## Definir y enviar una tarea

### Definir: en el worker

```python
# cola/tareas.py
@app.task
def procesar(i: int, segundos: float = 1.0) -> dict:
    …
    time.sleep(segundos)
    return {"i": i, "total": total, …}
```

- `@app.task` · Convierte una función en tarea
- `apply_async(...)` · Con opciones, como un retraso: `countdown=60`

### Enviar: quien la llama

```python
# productor.py
res = procesar.delay(7)      # AsyncResult
res.id                       # identificador
res.get(timeout=10)          # esperar el valor

extraer.apply_async(args=[texto], countdown=60)
```

- `tarea.delay(x)` · La **envía a la <!-- original: segundo_lector.txt -->cola y<!-- /original -->** devuelve un `AsyncResult` con su `id`
- `resultado.get(timeout=10)` · Espera el resultado; solo si hace falta

> Los argumentos viajan como **JSON**: enviar **identificadores**, no objetos grandes

---

<!-- diapositiva 59 -->

## Estados y result backend

<!-- imagen: diagrama de estados de una tarea de Celery -->

<!-- imagen: PENDING → STARTED → SUCCESS o FAILURE; STARTED ⇄ RETRY; PENDING → REVOKED -->

PENDING → STARTED → SUCCESS / FAILURE · RETRY (*reintento: vuelve a la cola*) · REVOKED (*cancelada*)

| | |
| --- | --- |
| **PENDING** | En cola… o desconocida |
| **STARTED** | Un worker la ejecuta |
| **SUCCESS** | Terminó; hay resultado |
| **FAILURE** | Lanzó una excepción |
| **RETRY** | Espera otro intento |
| **REVOKED** | Cancelada |

El **result backend** guarda el estado y el valor de cada tarea

> **PENDING no significa «en cola»**
> Es lo que devuelve cualquier identificador que el backend no conoce

---

<!-- diapositiva 60 -->

## El worker: concurrencia

```bash
# Terminal
$ celery -A tareas worker -c 4
```

Un worker con **4 procesos** (por defecto, uno por CPU)

**Worker**: proceso 1 · proceso 2 · proceso 3 · proceso 4

*cada proceso ejecuta una tarea a la vez*

**Tipos de pool**

| | |
| --- | --- |
| `prefork` | **Procesos**; por defecto. Para tareas que calculan |
| `threads` | **Hilos**. Para tareas que esperan (red, APIs) |

> **Regla práctica**
> Esperar → `threads` · Calcular → `prefork`

**`-c` decide cuántas tareas ejecuta a la vez cada worker**

---

<!-- diapositiva 61 -->

## Flower: monitorizar la cola en vivo

<!-- imagen: pantalla de Flower con sus pestañas numeradas 1 2 3 -->

1. **Workers**
   En línea, tareas activas, procesadas y fallidas
2. **Tasks**
   Historial: estado, argumentos, duración y worker
3. **Broker**
   Mensajes que esperan en cada cola

> **Si la cola crece sin parar**
> Faltan workers

*Flower: cinco workers en línea, uno por contenedor*

---

<!-- diapositiva 62 -->

## Ejemplo 3: carrera de workers

60 facturas de 1 segundo cada una: tiempo total **con 1 worker y con 5**

| 01 | 02 | 03 | 04 |
| --- | --- | --- | --- |
| **Abrir tablero y Flower** | **Lanzar con 1 worker** | **Escalar a 5** | **Relanzar y comparar** |
| Dos pestañas del navegador | 60 tareas: un solo color | `docker compose up -d --scale worker=5` | El mismo lote, cinco colores |

<!-- imagen: el tablero con 1 worker y con 5, y Flower con 5 workers -->

*1 worker, a mitad: 22 de 60 en 23 s* · *5 workers: 60 de 60 en 12,2 s* · *Flower: 5 workers en línea*

> **Resultado**
> **60,4 s → 12,2 s** sin tocar el código; el color de cada casilla indica qué worker la procesó

---

<!-- diapositiva 63 -->

## Dos formas de escalar, misma capacidad

### A · 4 contenedores Docker con `-c 1`

```bash
# Terminal
$ docker compose up -d --scale worker=4
# cada worker: celery -A tareas worker -c 1
```

worker 1 (proceso) · worker 2 (proceso) · worker 3 (proceso) · worker 4 (proceso)

*4 contenedores ×1 proceso = 4 tareas a la vez*

- **Si cae un contenedor:** pierdes 1 de 4 huecos
- **En Flower:** 4 workers, uno por contenedor
- **Memoria:** algo más (4 procesos principales)

### B · 1 contenedor Docker con `-c 4`

```bash
# Terminal
$ docker compose up -d --scale worker=1
# el worker: celery -A tareas worker -c 4
```

worker: proceso 1 · proceso 2 · proceso 3 · proceso 4

*1 contenedor ×4 procesos = 4 tareas a la vez*

- **Si cae el contenedor:** pierdes los 4 huecos
- **En Flower:** 1 worker con 4 procesos
- **Memoria:** menos (1 proceso principal)

**Capacidad total = contenedores × `-c`**

---

<!-- diapositiva 64 -->

## Colas y routing

Una aplicación puede tener **varias colas**, cada una con sus propios workers

<!-- imagen: el productor reparte entre la cola llm (dos workers) y la cola rapidas (tres workers) -->

**Productor** → `llm` (*lentas y caras*) → worker · worker; → `rapidas` (*emails, avisos*) → worker · worker · worker

```python
# tareas.py · definir y enrutar
# fichero tareas.py → módulo "tareas"
# app: registro central de tareas
app = Celery("tareas", broker=REDIS_URL)

@app.task
def extraer(texto): ...    # nombre: tareas.extraer
@app.task
def avisar(email): ...     # nombre: tareas.avisar

app.conf.task_routes = {   # nombre → cola
    "tareas.extraer": {"queue": "llm"},
    "tareas.avisar":  {"queue": "rapidas"},
    "<ruta.del.módulo>.<función>": {"queue": "<cola>"},
}
```

```bash
# Terminal · -Q: qué colas atiende este worker
$ celery -A tareas worker -Q llm -c 2
```

> **Sin bloqueos**
> Las tareas lentas **no bloquean** a las rápidas

> **Carga controlada**
> La concurrencia de la cola `llm` limita cuánto recibe el proveedor

---

<!-- diapositiva 65 -->

## Tareas periódicas: beat

**Beat:** proceso que envía tareas a la cola según un **horario**

**Beat** (a las 8:00 envía la tarea) → **Cola** (el mensaje espera) → **Worker** (la ejecuta)

```python
# tareas.py · horario
from celery.schedules import crontab

app.conf.beat_schedule = {
    "informe-diario": {
        "task": "tareas.informe_diario",
        "schedule": crontab(hour=8, minute=0),
    },
}
```

```bash
# Terminal
$ celery -A tareas beat
```

> **Beat solo dispara**
> Si no hay workers, las tareas se acumulan en la cola

> **`crontab(...)` o un intervalo**
> Cada día a las 8:00, o cada 30 segundos

> **Un único beat en marcha**
> Con dos, cada tarea se envía **dos veces**

---

<!-- diapositiva 66 -->

## El patrón completo: API + cola

**La API nunca espera: encola y responde**

```python
# api.py · FastAPI
from celery.result import AsyncResult

@api.post("/lotes", status_code=202)
def crear_lote(lote: Lote):
    res = procesar_lote.delay(lote.textos)
    return {"id": res.id}

@api.get("/lotes/{id}")
def estado_lote(id: str):
    res = AsyncResult(id, app=app)
    if res.successful():
        return {"estado": res.state,
                "resultado": res.result}
    return {"estado": res.state}
```

`AsyncResult(id)`: **consulta una tarea a partir de su id**

- El worker escribe **estado y resultado** en el result backend (en Redis)
- Cada `.state` **vuelve a consultar Redis**: ahora puede dar `STARTED` y, más tarde, `SUCCESS`
- **el id basta** para encontrar la tarea

<!-- imagen: diagrama de secuencia entre Cliente, API, Result backend, Cola y Worker -->

<!-- imagen: el cliente hace POST a la API, que encola y responde 202 + id; la cola entrega al worker, que escribe STARTED y luego SUCCESS + resultado en el result backend; cada GET del cliente hace que la API consulte el result backend -->

**Cliente** · **API** · **Result backend** · **Cola** · **Worker**

- `POST /lotes` → encola → `202 + id` → entrega → STARTED
- `GET /lotes/{id}` → consulta → STARTED → STARTED
- SUCCESS + resultado
- `GET /lotes/{id}` → consulta → SUCCESS → SUCCESS + resultado

> **4 minutos** de trabajo, **50 ms** de respuesta

---

<!-- diapositiva 67 -->

<!-- transcripcion: img/partes/05_pag_067.md -->
# Robustez y escalado
<!-- /transcripcion -->

---

<!-- diapositiva 68 -->

## Ack: cuándo confirma el worker

**Redis · cola** → mensaje → **worker** · ack

**Ack** (*acknowledgement*): el worker confirma que tiene el mensaje
Con ack, el broker lo **borra**; sin ack, lo **re-entrega** a otro worker

**Ack temprano** · confirma al recibir, antes de ejecutar (por defecto en Celery)

recibe → ack → ejecuta… → ✕ (*el worker muere*) → *el mensaje ya se borró* → **Tarea perdida**

- **Pro:** nunca se ejecuta dos veces
- **Contra:** puede quedar sin hacer

**Ack tardío** (`acks_late=True`) · confirma al terminar la tarea

recibe → ejecuta… → ✕ (*el worker muere*) → re-entrega → otro worker → ack → **Completada**

- **Pro:** ninguna tarea se pierde
- **Contra:** puede ejecutarse dos veces

**Ack temprano: puede perderse · Ack tardío: puede repetirse**

---

<!-- diapositiva 69 -->

## Configurar el ack tardío en Celery

```python
# cola/tareas.py
app.conf.update(
    task_acks_late=True,              # ack al terminar
    task_reject_on_worker_lost=True,
    broker_transport_options={"visibility_timeout": 20},
)
```

- `task_acks_late`
  Ack al terminar, para todas las tareas
- `task_reject_on_worker_lost`
  Si muere solo el **proceso hijo**, re-encola al instante. Sin él: ack y tarea fallida

**Visibility timeout:** cuánto espera Redis el ack antes de volver a entregar el mensaje

worker A (✕ *muere sin ack*) → Redis espera: **1 hora** por defecto → re-entrega → worker B

**Riesgos del ack tardío:** los tres acaban en **repetir** una tarea

| Efectos dobles | Tareas largas | Mensajes venenosos |
| --- | --- | --- |
| Muere tras enviar un email, antes del ack: **sale dos veces**. Exige un **control propio** de idempotencia | Si dura más que el `visibility_timeout`, Redis la re-entrega **mientras sigue viva** | Una tarea que siempre tumba su proceso se re-encola **sin fin** |

---

<!-- diapositiva 70 -->

## Garantías de entrega

| Como mucho una vez | Al menos una vez | Exactamente una vez |
| --- | --- | --- |
| Nunca se repite; **puede perderse** | Nunca se pierde; **puede repetirse** | En la práctica: al menos una vez **+ tareas idempotentes** |
| ack temprano | ack tardío | ack tardío + idempotencia |
| **Uso típico**<br>Avisos y métricas: perder uno no importa | **Uso típico**<br>La mayoría de los procesos de negocio | **Uso típico**<br>Cobros, altas y registros contables |
| **Ventaja**<br>Sin duplicados | **Ventaja**<br>Ninguna tarea se pierde | **Ventaja**<br>El mismo resultado aunque se repita |
| **Límite**<br>Trabajo perdido si el worker muere | **Límite**<br>La tarea debe tolerar repetirse | **Límite**<br>No lo da el broker: se diseña en la tarea |

---

<!-- diapositiva 71 -->

## Ejemplo 4: matar un worker a mitad de lote

Un worker cae **con el lote a medias** y no puede perderse ninguna factura

**3 workers ×4 procesos · tareas de 3 s**

| 01 | 02 | 03 | 04 |
| --- | --- | --- | --- |
| **Ack temprano** | **Ver las pérdidas** | **Activar `acks_late`** | **Ver la re-entrega** |
| Lanzar el lote y matar un worker: `docker kill` | 4 casillas marcadas como «perdida» | Repetir el lote y el `docker kill` | Otro worker las repinta a los 20 s: ×2 |

<!-- imagen: el tablero con ack temprano y con acks_late -->

*Ack temprano: 4 casillas perdidas* · *acks_late: 60 de 60, cuatro con ×2*

> **Valor de demo**
> `visibility_timeout` de 20 s para no esperar; por defecto, 1 hora

> **Resultado**
> Ack temprano: **56 de 60** (4 perdidas) · `acks_late`: **60 de 60**, con 4 casillas ejecutadas dos veces

---

<!-- diapositiva 72 -->

## Idempotencia

**Tarea idempotente:** ejecutarla dos veces deja el **mismo resultado** que ejecutarla una

**No idempotente: insertar una fila**

| id | número | total |
| --- | --- | --- |
| 1 | F-2026-1001 | 115,79 € |
| 2 | F-2026-1001 | 115,79 € |

*la misma tarea, ejecutada dos veces: dos filas*

**Idempotente: insertar o actualizar si ya existe (upsert)**

| id | número | total |
| --- | --- | --- |
| 1 | F-2026-1001 | 115,79 € |

*la misma tarea, ejecutada dos veces: una fila*

**Técnicas**, de la más simple a la más elaborada

| 1 · Hay un ID único | 2 · No hay ID único | 3 · Acción irreversible |
| --- | --- | --- |
| **Upsert** por ese ID: número de factura, email del cliente… | Crearlo con la **huella (hash) del contenido**: mismo texto, misma clave | Email o cobro: **anotar la operación** al hacerla y comprobar antes de repetir |

> **Nuestro caso:** `POST /facturas` hace upsert por número de factura: **201** la primera vez y **200** la segunda

---

<!-- diapositiva 73 -->

## Reintentos en Celery

### Automáticos: se declaran en el decorador

```python
# tareas.py
@app.task(
    autoretry_for=(httpx.TimeoutException,),
    retry_backoff=True,             # 1, 2, 4, 8… s
    retry_kwargs={"max_retries": 5})
def extraer(texto: str) -> dict: ...
```

`autoretry_for`: qué excepciones se reintentan · `retry_backoff`: espera exponencial

### Manuales: los decide el código

```python
# cola/tareas.py
@app.task(bind=True)
def extraer(self, texto: str) -> dict:
    try:
        return llm.extraer(texto)
    except llm.ErrorLLM as e:
        if e.codigo in (429, 503):
            raise self.retry(countdown=e.reintentar_en)
        raise
```

`bind=True`: la tarea recibe acceso a sí misma (`self`) para poder reintentarse con `self.retry(...)`

> **Vuelve a la cola**
> Cada reintento es un mensaje nuevo: puede atenderlo **otro worker**

---

<!-- diapositiva 74 -->

## Rate limiting contra una API de LLM

`rate_limit` limita el nº de **tareas de un tipo que se ejecutan en un intervalo**: una forma sencilla de proteger las que pueden provocar **errores 429** (ej.: llamar a una API externa)

<!-- imagen: cuatro workers pasan por un limitador hacia la API LLM; gráfico de peticiones por segundo frente al límite del proveedor -->

worker · worker · worker · worker → **Limitador** → **API LLM**

*peticiones por segundo* · *límite del proveedor*

**Celery:** `rate_limit` en la tarea

```python
# tareas.py
@app.task(rate_limit="30/m")
```

> **Es un límite por worker**
> 5 workers a 30/m = **150/m** al proveedor

> **Límite global**
> Una cola dedicada atendida por **un solo worker**

> **Más workers = más 429**
> Reintentar sin control lo agrava

> **Respetar `Retry-After`**
> `self.retry(countdown=...)` con ese valor

---

<!-- diapositiva 75 -->

## Canvas: componer tareas

`.delay()` lanza la tarea **en ese momento**. Para **diseñar un flujo** (`chain`, `group`, `chord`) usamos su **firma**, que no ejecuta nada:

- `task.s(texto)`: **recibe** el resultado anterior
- `task.si(texto)`: **ignora** el resultado anterior

### chain

a → b → c

En serie: el resultado de una entra en la siguiente

```python
# canvas
from celery import chain

chain(a.s(), b.s(), c.s())
a.s() | b.s() | c.s()   # con |
```

### group

● → a / a / a

En paralelo: devuelve la lista de resultados

```python
# canvas
from celery import group

group(a.s(t) for t in textos)
# no tiene operador
```

### chord

● → a / a / a → informe

Un group + una tarea final que recibe **todos** los resultados

```python
# canvas
from celery import chord

chord(grupo)(informe.s())
grupo | informe.s()   # = chord
```

**chain, group y chord son los nodos y aristas de un DAG**

---

<!-- diapositiva 76 -->

## Un chord: informe al terminar el lote

<!-- imagen: tablero de tareas con las 60 casillas y el informe a la derecha -->

*Al pintarse la última casilla aparece el informe (derecha)*

```python
# scripts/lanzar.py
firmas = [procesar.s(i, a.segundos, a.veneno)
          for i in range(a.n)]
if a.chord:
    chord(firmas)(informe.s())
else:
    group(firmas).apply_async()
```

- Las 60 tareas se reparten entre los workers
- `informe` se ejecuta **una vez**, al terminar la última

> **El informe**
> Total facturado y facturas OK o por revisar

> **Si falla una tarea del grupo**
> El informe **no se ejecuta**: `ChordError`

---

<!-- diapositiva 77 -->

## Prefect y Celery: dos niveles, no dos alternativas

| | Prefect | Celery |
| --- | --- | --- |
| **Nivel** | Capa de orquestación de pipelines | Cola de tareas distribuida, de bajo nivel |
| **Unidad** | Pipeline con dependencias | Tarea suelta |
| **Disparo** | Horario, evento o manual | Petición de una aplicación |
| **Latencia de arranque** | Segundos | Milisegundos |
| **Volumen** | Decenas de flows por minuto: registra cada estado | Cientos de tareas por segundo: compras, PDF subidos |
| **Visibilidad** | Grafo, estados y artifacts | Lista de tareas |
| **Caché y reanudación** | Incluidas | A mano |

> **Con Celery se puede montar un pipeline a mano**
> `chain`, `group`, `chord` y beat; pero dependencias, caché y trazabilidad las programamos nosotros

**Prefect cuando importa el proceso; Celery cuando importa el caudal**

---

<!-- diapositiva 78 -->

## Combinarlos: arquitectura de referencia

<!-- imagen: dos carriles que comparten limitador, API del LLM, API de negocio y base de datos -->

**En línea · respuesta inmediata al usuario**

**Usuario** → **API** (FastAPI) → **Cola** (Celery + Redis) → **Workers** (por cola)

**Por lotes · pipeline nocturno, informe y recargas**

**Horario o evento** → **Prefect** (orquesta el flow) → **Tasks** (extraer, validar, registrar)

**Compartido**

- **Limitador** → **API del LLM**
- **API de negocio** → **Base de datos**

| Reglas en un solo sitio | Escalado | Se comunican por API |
| --- | --- | --- |
| La API de negocio aporta reglas e idempotencia a los dos carriles | Más workers por cola; un work pool por tipo de pipeline | Un flow encola tareas; una tarea lanza un deployment |

---

<!-- diapositiva 79 -->

## Orquestador, cola de tareas y broker

Tres capas que se combinan: de más a menos conocimiento del proceso

↑ <!-- original: segundo_lector.txt -->más alto nivel<!-- /original -->

| | | |
| --- | --- | --- |
| **Orquestador** | Conoce el **grafo completo** y el estado de cada ejecución | **Prefect** |
| **Cola de tareas** | Reparte **tareas sueltas** entre workers; rápida y simple | **Celery** |
| **Broker de mensajes** | Solo **transporta mensajes**; no sabe qué es una tarea | **Redis** |

---

<!-- diapositiva 80 -->

## Límites y requisitos en producción

| En la demo | En producción |
| --- | --- |
| Prefect con SQLite y sin contraseña | **PostgreSQL y autenticación** |
| Redis sin persistencia | **Persistencia activada, o RabbitMQ** |
| Flower abierto y con historial en memoria | **Flower con login + métricas en Prometheus y Grafana** |
| Resultados y caché en disco local | **Almacenamiento compartido (S3)** |
| `visibility_timeout` de demo | **Ajustado a la tarea más larga** |

**Prometheus** guarda métricas a lo largo del tiempo · **Grafana** las dibuja en paneles y lanza alertas

---

<!-- diapositiva 81 -->

<!-- imagen: mapa del mundo con el logo de EBIS -->

USA
