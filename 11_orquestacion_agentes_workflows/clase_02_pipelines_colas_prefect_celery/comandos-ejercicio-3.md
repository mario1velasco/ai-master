# Ejercicio 3 · Comandos, en orden

Chuleta para hacer el Ejercicio 3 (repartir un lote con una cola de Celery). Los pasos y resultados esperados salen de `practicas/3_colas_celery.pdf`. Cada bloque lleva su `cd`, así que se puede pegar entero en la terminal (zsh acepta los comentarios `#`).

Las tareas de este ejercicio **no llaman al modelo**: no gastan tokens. Aquí no se escribe código: se lanzan comandos y se mira qué pasa.

---

## 0. El entorno

Es **el mismo del Ejercicio 2**, la mitad de Celery: `redis` (broker y resultados), `worker`, `flower` y `tablero`. Si sigue en marcha, no hay que hacer nada.

```bash
cd ~/ebis/11_orquestacion_agentes_workflows/clase_02_pipelines_colas_prefect_celery/practicas/ebis-pipelines

# los siete servicios en «Up»
docker compose ps

# los workers de Celery que responden (debe salir «pong»)
docker compose exec lab sh -c 'cd /lab/cola && celery -A tareas inspect ping'
```

Si lo paraste (Docker Desktop apagado o `docker compose stop`):

```bash
cd ~/ebis/11_orquestacion_agentes_workflows/clase_02_pipelines_colas_prefect_celery/practicas/ebis-pipelines

# si Docker no responde, arrancar Docker Desktop y esperar a «Docker listo»
systemctl --user start docker-desktop
docker info >/dev/null && echo "Docker listo"

# levantar el entorno
docker compose up -d
docker compose ps
```

Abre en el navegador las dos pestañas que vas a mirar todo el rato:

| Qué | Dirección | Para qué |
|---|---|---|
| **Tablero** | http://localhost:8090 | Una casilla por tarea, del color del worker que la hizo |
| **Flower** | http://localhost:5555 | Workers en línea y tareas de cada uno (pestaña **Workers**) |

**En mi máquina (22-12-2026):** entorno en marcha desde el Ejercicio 2; Flower y el tablero responden; 1 worker de Celery conectado (`pong`), con 1 proceso (`-c 1`) y ack temprano (`ACKS_LATE=0`); la cola vacía.

### Las tres piezas que vas a usar

| Fichero | Qué es |
|---|---|
| `lab/cola/tareas.py` | La aplicación Celery: broker y resultados en Redis, la configuración del ack y las tareas `procesar` (una casilla) e `informe` (el final del chord) |
| `lab/scripts/lanzar.py` | El **productor**: mete N tareas en la cola y vuelve al instante (`--segundos`, `--chord`) |
| `scripts/workers.sh N [procesos] [late]` | Arranca **N workers**, cada uno con `procesos` a la vez (por defecto 1); con `late`, ack tardío |

---

## Parte 1 · Escalar los workers

**1. Un solo worker.** 30 tareas de 1 segundo:

```bash
cd ~/ebis/11_orquestacion_agentes_workflows/clase_02_pipelines_colas_prefect_celery/practicas/ebis-pipelines

./scripts/workers.sh 1
./scripts/lab.sh python scripts/lanzar.py 30
```

`lanzar.py` vuelve al instante: enviar una tarea solo es escribir un mensaje en Redis. Esperado: en el tablero las casillas se pintan **de una en una y de un solo color**; tarda **unos 30 s**.

Antes de seguir, piensa: ¿cuánto tardará el mismo lote con tres workers?

**2. Tres workers.** El mismo lote:

```bash
cd ~/ebis/11_orquestacion_agentes_workflows/clase_02_pipelines_colas_prefect_celery/practicas/ebis-pipelines

./scripts/workers.sh 3
./scripts/lab.sh python scripts/lanzar.py 30
```

Esperado: **unos 10 s**, **tres colores**, unas 10 casillas por worker; en Flower (**Workers**) los tres en línea. Sin tocar el productor ni las tareas: **escalar una cola es añadir consumidores**.

> Cada worker arranca con `-c 1` (un proceso). El segundo argumento de `workers.sh` cambia cuántos procesos tiene cada uno, es decir, cuántas tareas ejecuta a la vez.

**Qué hace.**
- `workers.sh N` recrea el servicio `worker` con N contenedores. Cada uno es un consumidor que se conecta a la misma cola de Redis.
- `lanzar.py 30` es el productor. Borra el tablero anterior y mete 30 mensajes `procesar(i)` en la cola (un `group`). Después termina: no espera a que se hagan.
- Cada worker coge un mensaje, pinta su casilla («en proceso»), duerme 1 s y la marca «hecha» con su nombre.
- Con `worker_prefetch_multiplier=1`, cada proceso reserva solo el mensaje que está ejecutando. Por eso el reparto sale parejo y ningún worker acapara tareas.
- El tiempo baja en proporción al número de workers: 30 tareas × 1 s ÷ 3 workers ≈ 10 s.

**En mi máquina (22-12-2026):**

| Prueba | Workers que responden (`inspect ping`) | Resultado | Tiempo | Reparto |
|---|---|---|---|---|
| 1 worker, 30 tareas de 1 s | 1 | 30 de 30 hechas | **30,1 s** | 30 en el único worker |
| 3 workers, 30 tareas de 1 s | 3 | 30 de 30 hechas | **10,1 s** | **10 / 10 / 10** |

Ninguna tarea se ejecutó dos veces. Escalar de 1 a 3 workers dividió el tiempo entre 3 sin tocar ni el productor ni las tareas.

Para sacar esos números sin mirar el tablero, usa el bloque **«Medir el último lote»** de la sección *Comandos para mirar*. Lánzalo cuando el lote haya terminado.

---

## Parte 2 · Un worker se cae a mitad del lote

Mira antes la configuración en `lab/cola/tareas.py`: `task_acks_late=ACKS_LATE` (0 confirma al empezar, 1 al terminar) y `visibility_timeout: 20` (cuánto espera Redis el ack antes de dárselo a otro worker; 20 s es un valor de demo, por defecto es una hora).

**1. Ack temprano (por defecto).** 3 workers con 2 procesos cada uno, 30 tareas de 3 s, y matar un worker **unos 4 segundos después** de lanzar el lote. El `sleep 4 && docker kill` va en la misma línea que el lanzamiento, así no hay que cronometrar a mano:

```bash
cd ~/ebis/11_orquestacion_agentes_workflows/clase_02_pipelines_colas_prefect_celery/practicas/ebis-pipelines

./scripts/workers.sh 3 2
sleep 5      # que los 3 workers terminen de conectarse a Redis
./scripts/lab.sh python scripts/lanzar.py 30 --segundos 3 && sleep 4 && docker kill ebis-s2-worker-2
```

Si prefieres matarlo tú cuando veas casillas en marcha en el tablero, quita el `&& sleep 4 && docker kill …` y lanza aparte `docker kill ebis-s2-worker-2`.

Espera unos 30 s. Esperado: el resto del lote termina, pero **2 casillas quedan como «perdida»** y no vuelven nunca (28 de 30). ¿Por qué dos? El worker tenía dos procesos y cada uno ya había confirmado (al recibirla) la tarea que estaba haciendo: Redis las había borrado y nadie las repite.

**2. Ack tardío.** Lo mismo con `late`:

```bash
cd ~/ebis/11_orquestacion_agentes_workflows/clase_02_pipelines_colas_prefect_celery/practicas/ebis-pipelines

./scripts/workers.sh 3 2 late
sleep 5
./scripts/lab.sh python scripts/lanzar.py 30 --segundos 3 && sleep 4 && docker kill ebis-s2-worker-2
```

Esperado: las 2 casillas del worker caído **se quedan quietas unos 20 s** (el `visibility_timeout`) mientras el resto avanza; después Redis se las entrega a otro worker, que las **repinta con su color y una marca ×2**. Resultado: **30 de 30, con 2 ejecutadas dos veces**.

> Mientras esperan, el tablero ya las pinta en rojo como «perdida». Marca así cualquier casilla que lleva en proceso más de `segundos + 4` s, porque no sabe si alguien la va a repetir. Con ack tardío **no están perdidas**: a los ~20 s cambian de color y salen con ×2.

> **Ack temprano: puede perderse · Ack tardío: puede repetirse.** La marca ×2 es el precio de no perder nada, y por eso las tareas tienen que ser **idempotentes**: hacerlas dos veces debe dejar lo mismo que hacerlas una. Es lo que hace `POST /facturas` en el Ejercicio 2 (registrar dos veces la misma factura no la duplica).

**Qué hace.**
- `workers.sh 3 2` recrea los 3 workers con `-c 2`, así que cada uno ejecuta 2 tareas a la vez (6 en total). Con `late` arrancan con `ACKS_LATE=1`, y el código de `tareas.py` no se toca.
- `docker kill` mata el contenedor de golpe (SIGKILL, código de salida 137), igual que un corte de luz. El worker no tiene tiempo de avisar a Redis ni de terminar lo que tenía entre manos.
- **Ack temprano:** el worker confirmó cada mensaje al recibirlo y Redis lo borró. Al morir, sus 2 tareas en curso ya no existen en ninguna parte.
- **Ack tardío:** el worker confirma al terminar. Sus 2 tareas siguen en Redis como «entregadas sin confirmar». Pasado el `visibility_timeout` (20 s), Redis las devuelve a la cola y otro worker las hace desde el principio. La tarea sabe que es la segunda vez porque el contador `ejecuciones` de su casilla vale 2.
- Los otros 2 workers absorben el resto del lote. El tiempo total apenas cambia (unos 30 s en los dos casos), porque las 2 tareas repetidas caben mientras los demás terminan.

**En mi máquina (22-12-2026):** las dos veces maté `ebis-s2-worker-2` unos 4 s después de lanzar el lote.

| Prueba | Al final | Casillas afectadas | Tiempo del lote | Reparto de las hechas |
|---|---|---|---|---|
| Ack temprano (`ACKS_LATE=0`) | **28 hechas · 2 perdidas** · 0 repetidas | 8 y 11, del worker muerto; no volvieron | 29,5 s | 13 / 13 y 2 del worker muerto (las que acabó antes de morir) |
| Ack tardío (`ACKS_LATE=1`) | **30 hechas · 0 perdidas · 2 repetidas** | 7 y 8: las repintaron los otros dos workers, una cada uno, con ×2 | 29,7 s | 13 / 15 y 2 del worker muerto |

Cómo evolucionó el lote con ack tardío, mirando el tablero cada pocos segundos después del `kill`:

| Momento | Hechas | En rojo (esperando) | En cola | Qué pasa |
|---|---|---|---|---|
| kill + 6 s | 14 | 2 (casillas 7 y 8) | 10 | Los 2 workers vivos siguen con la cola |
| kill + 14 s | 26 | 2 | 0 | La cola se vacía; 7 y 8 siguen quietas |
| kill + 22 s | 28 | 2 | 0 | Solo faltan las dos del worker muerto |
| kill + 30 s | **30** | 0 | 0 | Redis las ha devuelto: hechas por otros, **×2** |

Si `docker kill` dice `No such container`, mira los nombres:

```bash
cd ~/ebis/11_orquestacion_agentes_workflows/clase_02_pipelines_colas_prefect_celery/practicas/ebis-pipelines
docker compose ps worker
```

---

## Parte 3 · Un chord para el informe

`lanzar.py --chord` envía el lote así: `chord(firmas)(informe.s())`. Las 30 tareas `procesar` van en paralelo (fan-out) y, cuando terminan **todas**, se ejecuta **una vez** la tarea `informe` con los 30 resultados (fan-in).

```bash
cd ~/ebis/11_orquestacion_agentes_workflows/clase_02_pipelines_colas_prefect_celery/practicas/ebis-pipelines

./scripts/workers.sh 3
./scripts/lab.sh python scripts/lanzar.py 30 --chord
```

Esperado: al pintarse la última casilla aparece el recuadro **Informe (chord)** con 30 facturas, el importe total y cuántas son OK o para revisar. Es el mismo fan-out + fan-in del `.map()` y el informe del Ejercicio 2, pero con una cola y sin un grafo visible. El chord necesita el result backend (Redis) para saber cuándo han terminado todas, y si una tarea del grupo falla, el informe no se ejecuta.

**Qué hace.**
- `chord(firmas)(informe.s())` tiene dos partes:
  - **cabecera:** las 30 firmas `procesar.s(i, …)`, un grupo que va a la cola como siempre (fan-out);
  - **callback:** `informe.s()`, que todavía no se encola.
- Cada `procesar` devuelve un diccionario (`{"i", "total", "estado"}`) que se guarda en el **result backend** (Redis, db 1).
- Celery lleva en Redis la cuenta de cuántas tareas del grupo han terminado. Cuando terminan las 30, encola **una** tarea `informe` con la lista de los 30 resultados (fan-in).
- `informe` suma importes y cuenta OK (< 1000) y revisar (≥ 1000). Escribe el resumen en `tablero:informe` (db 2), y el tablero lo pinta en el recuadro.
- Lo ejecuta cualquier worker libre: es una tarea más de la cola.
- Comparado con el Ejercicio 2:
  - `chord` hace lo mismo que `extraer.map(...)` seguido de `informe(validadas.result(), …)`;
  - pero no hay grafo en ninguna UI: el «grafo» es la cuenta que lleva Redis.

**En mi máquina (22-12-2026):** 3 workers con ack temprano.

| Qué | Resultado |
|---|---|
| Lote | 30 de 30 hechas en **10,1 s**, 10 / 10 / 10 por worker |
| A los 5 s | 15 hechas, 9 en cola, **sin informe** todavía |
| Al terminar | Recuadro **Informe (chord)**: **30 facturas · 28.433,25 · 16 OK · 14 revisar**, generado por el worker 3 |
| ¿Cuántas veces se ejecutó `informe`? | **Una** (`received` / `succeeded` una sola vez en los logs, en 0,001 s) |
| ¿Cuándo? | 16:15:01, el mismo segundo en que terminó la última casilla (16:15:01.186) |
| ¿Cuadran los números? | Sí: recalculando los 30 importes con la fórmula de `procesar` sale 28.433,25, 16 y 14 |

Para comprobar tú que el informe se ejecutó una sola vez y quién lo hizo:

```bash
cd ~/ebis/11_orquestacion_agentes_workflows/clase_02_pipelines_colas_prefect_celery/practicas/ebis-pipelines

# una línea «received» y una «succeeded» de tareas.informe, en un solo worker
docker compose logs --since 5m worker | grep -E "tareas\.informe\[.*\] (received|succeeded)"

# el informe tal como lo guardó en Redis
docker compose exec redis redis-cli -n 2 HGETALL tablero:informe
```

---

## Comandos para mirar

```bash
cd ~/ebis/11_orquestacion_agentes_workflows/clase_02_pipelines_colas_prefect_celery/practicas/ebis-pipelines

# workers en marcha y su estado
docker compose ps worker

# qué workers responden y qué está haciendo cada uno
docker compose exec lab sh -c 'cd /lab/cola && celery -A tareas inspect ping'
docker compose exec lab sh -c 'cd /lab/cola && celery -A tareas inspect active'

# mensajes esperando en la cola
docker compose exec redis redis-cli -n 0 LLEN celery

# el informe del último chord
docker compose exec redis redis-cli -n 2 HGETALL tablero:informe

# los logs de un worker (qué tareas recibe y termina)
docker compose logs --tail 20 worker
```

**Medir el último lote.** Pide al tablero su resumen (`/estado`, lo mismo que pinta la página) y saca las casillas hechas, perdidas y repetidas, los mensajes que siguen en cola, el tiempo del lote, el reparto por worker y qué casillas se perdieron o se repitieron. Se puede lanzar en mitad del lote para verlo avanzar:

```bash
curl -s localhost:8090/estado | python3 -c '
import json, sys, collections
s = json.load(sys.stdin)
print({k: s[k] for k in ("hechas", "perdidas", "repetidas", "en_cola", "segundos")})
print("por worker", dict(collections.Counter(c["worker"] for c in s["casillas"] if c["estado"] == "hecha")))
print("perdidas", [i + 1 for i, c in enumerate(s["casillas"]) if c["estado"] == "perdida"])
print("x2", [(i + 1, c["worker"]) for i, c in enumerate(s["casillas"]) if c["ej"] > 1])
'
```

---

## Comprobación guiada

| Prueba | Esperado |
|---|---|
| 30 tareas de 1 s con 1 worker | Unos 30 s, un solo color |
| 30 tareas de 1 s con 3 workers | Unos 10 s, tres colores; 3 workers en línea en Flower |
| Matar un worker con ack temprano | 28 de 30 hechas y 2 perdidas |
| Matar un worker con ack tardío | 30 de 30 hechas y 2 ejecutadas ×2, unos 20 s después |
| Lote con `--chord` | Recuadro *Informe (chord)* con 30 facturas |

---

## Para terminar

```bash
cd ~/ebis/11_orquestacion_agentes_workflows/clase_02_pipelines_colas_prefect_celery/practicas/ebis-pipelines

# dejar un solo worker, sin acks_late (como al principio)
./scripts/workers.sh 1

# parar el entorno conservando los datos (añade -v para borrar también los datos)
docker compose down
```

## Si algo falla

| Síntoma | Qué hacer |
|---|---|
| El tablero muestra casillas grises de un lote anterior o tareas que no lanzaste | Quedan mensajes viejos en la cola: `docker compose exec redis redis-cli -n 0 FLUSHDB` y vuelve a lanzar |
| Flower muestra workers *Offline* | Son los contenedores eliminados al escalar; desaparecen solos a los 10 s |
| Con ack temprano se pierden más o menos de 2 casillas | Depende de cuándo mates el worker; si ya no tenía tareas en curso, no se pierde ninguna. Repite y mátalo antes |
| Con ack tardío las casillas no se repintan | Espera al menos 20 s y comprueba que arrancaste los workers con `late` |
| `No such container` en `docker kill` | Mira los nombres con `docker compose ps worker` |
| `service "lab" is not running` | `docker compose up -d` |
| `failed to connect to the docker API` | Docker Desktop no está arrancado (sección 0 de `comandos-ejercicio-2.md`) |
