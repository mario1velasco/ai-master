# Ejercicio 2 · Comandos, en orden

Chuleta para desplegar el entorno de la sesión 2 y hacer el Ejercicio 2 (Prefect). Los pasos y resultados esperados salen de `practicas/2_pipeline_prefect.pdf`. Lo marcado **«En mi máquina (22-12-2026)»** es lo que salió al hacerlo de verdad, con el código que se escribió y qué hace.

Todos los comandos se lanzan **desde `ebis-pipelines/`**:

```bash
cd ~/ebis/11_orquestacion_agentes_workflows/clase_02_pipelines_colas_prefect_celery/practicas/ebis-pipelines
```

Hacen falta **dos terminales** en esa carpeta: **A** (panel del modelo y, al final, el deployment) y **B** (el resto).

---

## 0. Antes de empezar (mi máquina, Linux con Docker Desktop)

En esta máquina solo hay **Docker Desktop** (no hay servicio `docker` del sistema), así que hay que arrancarlo:

```bash
systemctl --user start docker-desktop      # o abrir Docker Desktop desde el menú
docker info >/dev/null && echo "Docker listo"   # repetir hasta que diga «Docker listo» (1-2 min)
```

**Si Docker Desktop no arranca** («An unexpected error occurred», en el log `adding watch path: no space left on device`): no es el disco, es que se agotó el límite de **inotify** del sistema (vigilar ficheros). El 22-12-2026 VS Code usaba 65.102 de los 65.536 permitidos. Se sube el límite (una vez; queda guardado tras reiniciar) y se vuelve a arrancar Docker Desktop:

```bash
echo 'fs.inotify.max_user_watches=524288' | sudo tee /etc/sysctl.d/60-inotify.conf
echo 'fs.inotify.max_user_instances=512'  | sudo tee -a /etc/sysctl.d/60-inotify.conf
sudo sysctl --system | grep inotify        # debe mostrar los dos valores nuevos
systemctl --user restart docker-desktop
```

Comprobaciones:

```bash
docker context ls                          # el activo (*) debe ser desktop-linux
ss -ltn | grep -E ':(4200|5555|6379|8000|8090)\b' || echo "puertos libres"
```

Si el entorno de la **sesión 1** está en marcha, páralo (también usa el puerto 8000):

```bash
cd "../../../clase_01_workflow_n8n/Ejercicios/Enunciado - Ejercicio 0.Desplegar el entorno de n8n/ebis-n8n" && docker compose stop && cd -
```

> **Importante cada vez que edites `mi_lote.py` o `mi_deployment.py`.** En esta máquina el contenedor `lab` puede seguir viendo **la versión vieja** del fichero: el editor guarda creando un fichero nuevo con el mismo nombre y Docker Desktop (que comparte las carpetas a través de su máquina virtual) no siempre se entera. Antes de ejecutar, comprueba que el contenedor ve lo mismo que tú; si no, reinicia solo `lab` (no borra nada):
>
> ```bash
> docker compose exec lab md5sum /lab/flows/mi_lote.py; md5sum lab/flows/mi_lote.py   # deben coincidir
> docker compose restart lab                                                        # si no coinciden
> ```

---

## Parte 1 · Desplegar el entorno

**1. El `.env`** (ya copiado de `.env.example`). Edítalo y cambia `sk-...` por tu clave en `OPENAI_API_KEY`. Con OpenRouter: quita el `#` de `OPENAI_BASE_URL`, pon `https://openrouter.ai/api/v1` y `OPENAI_MODEL=openai/gpt-5.4-mini`. No se sube a git (está en `.gitignore`).

```bash
cp .env.example .env        # solo si no existe
code .env                   # o tu editor
```

**2. Levantar los siete servicios** (la primera vez tarda 5-10 min: construye dos imágenes):

```bash
docker compose up -d --build
docker compose ps           # los siete en «Up»: prefect-server, redis, api, lab, worker, flower, tablero
```

**3. Abrir en el navegador**

| Servicio | Dirección |
|---|---|
| Prefect | http://localhost:4200 |
| EBIS Facturas API | http://localhost:8000/docs |

Si sale la interfaz antigua con aviso de «V1 UI», pulsa **Switch to V2 UI**.

**4. Comprobar a qué servidor informa el código**

```bash
docker compose exec lab env | grep PREFECT_API_URL     # PREFECT_API_URL=http://prefect-server:4200/api
```

**5. Primer flow: el DAG que se dibuja solo**

```bash
./scripts/lab.sh python flows/e1_ventas.py              # en serie: ~16 s
./scripts/lab.sh python flows/e1_ventas.py --paralelo   # en paralelo: ~9 s
```

Compara los dos grafos en **Runs**. Los enlaces de los logs dicen `prefect-server:4200`: en el navegador, cámbialo por `localhost`.

**En mi máquina (22-12-2026):** Docker Desktop no arrancaba por el límite de inotify (sección 0); tras subirlo, `docker compose up -d --build` dejó los siete servicios en «Up», Prefect, Flower y el tablero respondiendo y `PREFECT_API_URL=http://prefect-server:4200/api` en `lab`. Dentro de `lab`: Prefect 3.9.6, Celery 5.7.0 y OpenAI 3.68.0. El paso 5 (`e1_ventas.py`) no lo he lanzado: está para que lo veas tú.

---

## Parte 2 · Tu pipeline con `.map()`

Edita `lab/flows/mi_lote.py`: sustituye `resumen = {}` por las cinco líneas del enunciado (con 4 espacios de sangría). Después:

```bash
./scripts/lab.sh python flows/mi_lote.py
```

Esperado: `Lote terminado: {'OK': 4, 'revisar': 5, 'rechazar': 1} · coste LLM 0.00… $`; 32 task runs; artifacts `mi-lote` y `mi-lote-resumen`.

**El código** (en el hueco de la Parte 2):

```python
    textos = leer_lote(n, cambiar)
    facturas = extraer.map(textos)          # fan-out: una task run por factura
    validadas = validar.map(facturas)
    altas = registrar.map(validadas)
    resumen = informe(validadas.result(), altas.result(), llm.coste_usd() - coste_inicial)
```

**Qué hace:** `leer_lote` da los 10 textos; `extraer.map` lanza **una extracción por factura, todas a la vez**, y devuelve al instante una lista de *futures* (vales por resultados que aún no existen). Al pasar esa lista a `validar.map` y luego a `registrar.map`, Prefect dibuja solo las flechas **elemento a elemento**: la factura 3 se valida en cuanto termina su extracción, sin esperar a las demás. `.result()` espera a todas porque `informe` las necesita juntas (**fan-in**). No se declara el grafo en ningún sitio: pasar un future a otra task = dibujar una arista.

**En mi máquina (22-12-2026):** run `nifty-chamois`, Completed en 3,4 s; `{'OK': 4, 'revisar': 5, 'rechazar': 1}`, coste 0,0047 $; **32 task runs**; artifacts `mi-lote` y `mi-lote-resumen`. En el log las tareas no salen en orden de factura (se valida la 3 mientras la 5 aún se extrae) y `informe` va la última. La F-2026-1009 se rechaza (sin CIF) y las 5 de 1.000 € o más quedan para revisar: reglas de la API, no del pipeline.

---

## Parte 3 · Reintentos con una API inestable

```bash
# Terminal A: panel del modelo (se queda abierto)
./scripts/lab.sh python scripts/panel.py

# Terminal B:
./scripts/caos.sh on                                    # 30 % de las peticiones devuelven 503
./scripts/lab.sh python flows/mi_lote.py                # sin reintentos: Failed
# ...escribe el hueco de la Parte 3 en mi_lote.py (extraer.with_options(retries=..., ...))
./scripts/lab.sh python flows/mi_lote.py --reintentos 4 # Completed, más peticiones que facturas
./scripts/caos.sh off
```

**El código** (en el hueco de la Parte 3):

```python
    extraer = extraer.with_options(
        retries=reintentos,
        retry_delay_seconds=exponential_backoff(backoff_factor=1),   # 1, 2, 4, 8 s
    )
```

**Qué hace:** `with_options` crea una **copia** de la task con otras opciones, sin tocar su código. `retries` es cuántos intentos extra tiene si lanza una excepción, y `exponential_backoff` **duplica la espera** en cada intento (1, 2, 4, 8 s): si el modelo está saturado, insistir al mismo ritmo lo empeora. Sin `--reintentos`, vale 0 y todo sigue como en la Parte 2.

**En mi máquina (22-12-2026)**, con el 30 % de 503 inyectados:

| Ejecución | Resultado |
|---|---|
| Sin reintentos (`lean-robin`) | 4 de 10 extracciones fallan con 503, sus validaciones no se ejecutan y el run acaba en **Failed** |
| `--reintentos 4` (`accomplished-bandicoot`) | **Completed**, `{'OK': 4, 'revisar': 5, 'rechazar': 1}`. Tres facturas fallaron una vez y salieron al primer reintento (1 s); la F-2026-1009 falló cuatro veces seguidas, con esperas de **1, 2, 4 y 8 s**, y salió en el último intento. **17 peticiones para 10 facturas** (7 fallos): con un proveedor real, cada reintento que llega al modelo se paga |

Un primer intento con `--reintentos 4` también acabó en Failed sin ningún «Retry»: el contenedor aún leía el `mi_lote.py` viejo (ver el aviso de la sección 0).

En el editor, `extraer.with_options` sale subrayado en rojo («Cannot access attribute "with_options" for class "FunctionType"»): es un aviso falso del comprobador de tipos, que no entiende el decorador `@task`. El código funciona.

---

## Parte 4 · Relanzar sin volver a pagar

Escribe el hueco de la Parte 4 en `mi_lote.py` (`if cache: ...`). Después:

```bash
docker compose stop api
./scripts/lab.sh python flows/mi_lote.py --cache        # 10 extracciones pagadas; Failed (ConnectError)
docker compose start api
./scripts/lab.sh python flows/mi_lote.py --cache        # 0 peticiones al modelo; Completed
./scripts/lab.sh python flows/mi_lote.py --cache --cambiar 1   # solo 1 petición nueva
```

**El código** (en el hueco de la Parte 4):

```python
    if cache:
        extraer = extraer.with_options(
            cache_policy=INPUTS + TASK_SOURCE,
            cache_expiration=timedelta(days=1),
        )
```

**Qué hace:** otra copia de la task, ahora con **caché**. Cada resultado se guarda en disco (en el volumen `lab_home`) con una **clave** hecha con `INPUTS` (los argumentos: el texto de la factura) y `TASK_SOURCE` (el código de `extraer_factura`). Si al relanzar la clave ya existe, Prefect lee el resultado guardado y **no llama al modelo** (estado `Cached`). Si cambia el texto de una factura o el código de la task, cambia la clave y se vuelve a extraer. `cache_expiration` hace que valga un día. La política por defecto mete además la ejecución en la clave, así que al relanzar no reutilizaría nada; por eso se elige esta.

**En mi máquina (22-12-2026):**

| Paso | Resultado |
|---|---|
| API parada + `--cache` (`omniscient-kudu`) | Las 10 extracciones se hacen y se pagan (**10 peticiones**); `validar` no encuentra la API (`ConnectError`) y el run acaba en **Failed** |
| API en marcha + `--cache` (`wild-whale`) | **0 peticiones**: las 10 extracciones salen de la caché (`Cached(type=COMPLETED)`), **Completed**, coste **0,0000 $**. El resumen dice 0 nuevas y **10 «ya existían»**: registrar otra vez no duplica (la API responde 200), y esa idempotencia es lo que deja relanzar sin miedo |
| `--cache --cambiar 1` (`versatile-tortoise`) | **1 petición** (0,0005 $): cambia el importe de la primera factura, su texto y su clave; las otras 9 salen de la caché |

Antes de lanzarlo hubo que reiniciar `lab`: tras 2 minutos seguía viendo el `mi_lote.py` sin la caché (aviso de la sección 0).

---

## Parte 5 · Programar el lote con un deployment

Edita `lab/flows/mi_deployment.py`: sustituye `pass` por `mi_lote.serve(...)` del enunciado.

```bash
# Terminal A (cierra antes el panel con Ctrl+C):
./scripts/lab.sh python flows/mi_deployment.py          # «Your flow 'mi-lote' is being served…»

# En la interfaz: Deployments → nocturno → Run → Custom run → n = 3 → Submit
# O desde la terminal B:
./scripts/lab.sh prefect deployment run 'mi-lote/nocturno' --param n=3
```

Esperado: horario a las 02:00 y un run de 11 task runs. Para terminar, Ctrl+C en la terminal A.

**El código** (en `mi_deployment.py`, en lugar de `pass`):

```python
    mi_lote.serve(
        name="nocturno",
        schedules=[Cron("0 2 * * *", timezone="Europe/Madrid")],   # cada noche a las 02:00
        parameters={"n": 5, "reintentos": 3},
    )
```

**Qué hace:** registra en el servidor un **deployment**: qué flow lanzar (`mi-lote`), **cuándo** (`schedules`: el cron `0 2 * * *` es «a las 02:00 todos los días», hora de Madrid) y **con qué argumentos** (`parameters`). Se lanza como `mi-lote/nocturno`. Además, `serve` deja el proceso **a la escucha**: cada pocos segundos pregunta al servidor si hay algún run de este deployment y, si lo hay, lo ejecuta. El servidor **programa** las ejecuciones pero **no ejecuta código**: si el proceso `serve` no está en marcha, los runs programados se quedan esperando. En producción, ese proceso se cambia por un work pool y un worker.

**En mi máquina (22-12-2026):**

- Al arrancar respondió `Your flow 'mi-lote' is being served and polling for scheduled runs!`.
- En el servidor: deployment `nocturno` con parámetros `{'n': 5, 'reintentos': 3}`, horario `0 2 * * *` (Europe/Madrid, activo) y los próximos runs programados el 23, 24 y 25/12/2026 a las 02:00.
- Lanzado a mano desde la terminal con `--param n=3`: el servidor creó el run `dainty-leech` con `{'n': 3, 'reintentos': 3}` (el `n` que le pasas cambia; el resto sale del deployment), el proceso `serve` lo recogió y terminó en **Completed** en 3,6 s con **11 task runs** (1 + 3 + 3 + 3 + 1), `{'OK': 2, 'revisar': 1, 'rechazar': 0}` y 0,0014 $.
- Después se paró `serve` (el equivalente a Ctrl+C). Los runs de las 02:00 siguen programados en el servidor, pero sin `serve` no se ejecutan: no gastan nada.

Antes de arrancarlo hubo que reiniciar `lab`: el contenedor seguía viendo el `mi_deployment.py` con `pass` (aviso de la sección 0).

**Para probar tú el *Custom run* desde la interfaz:** arranca `serve` en la terminal A, ve a **Deployments → nocturno → Run → Custom run**, cambia `n` a 3 y pulsa **Submit**. Verás el run aparecer en la terminal A. Para terminar, Ctrl+C.

---

## Comandos para mirar (sin ejecutar nada nuevo)

No llaman al modelo ni cuestan nada. Desde `ebis-pipelines/`; si las tablas salen cortadas («COMP…»), ensancha la terminal.

```bash
./scripts/lab.sh prefect flow-run ls --limit 10                 # últimos runs: nombre, estado y cuándo
./scripts/lab.sh prefect flow-run inspect <ID>                  # un run al detalle (parámetros, estado, duración)
./scripts/lab.sh prefect flow-run logs <ID>                     # sus logs (los reintentos de la Parte 3, los Cached de la 4)
./scripts/lab.sh prefect deployment ls                          # deployments: mi-lote/nocturno
./scripts/lab.sh prefect deployment inspect 'mi-lote/nocturno'  # su horario y parámetros
./scripts/lab.sh prefect artifact ls                            # artifacts: mi-lote (tabla) y mi-lote-resumen
./scripts/lab.sh prefect artifact inspect mi-lote-resumen --limit 1   # el último resumen (OK, revisar, nuevas, ya existían, coste)

docker compose exec redis redis-cli -n 3 HGETALL llm:stats      # contadores del modelo: peticiones, ok, e5xx, tokens y coste
curl -s localhost:8000/facturas -H 'X-API-Key: ebis-demo-2026'  # facturas registradas en la API
docker compose ps                                               # estado de los siete servicios
```

Y en el navegador, Prefect en http://localhost:4200 (**Runs**, **Deployments**, **Artifacts**, **Event Feed**) y la API en http://localhost:8000/docs.

---

## Comprobación guiada

| Qué | Dónde | Esperado |
|---|---|---|
| El código informa al servidor | Runs | Runs de `informe-ventas` y `mi-lote` |
| Paralelo frente a serie | Runs → informe-ventas | ~16 s y ~9 s |
| Fan-out con `.map()` | Run de mi-lote | 32 task runs; artifacts `mi-lote` y `mi-lote-resumen` |
| Reintentos | Logs y panel | Completed con `--reintentos 4`; más peticiones que facturas |
| Caché | Panel y artifact de resumen | 0 peticiones al relanzar; 1 con `--cambiar 1` |
| Deployment | Deployments → nocturno | Horario 02:00 y un run de 3 facturas |

---

## Parar y reiniciar

```bash
./scripts/reset.sh            # contadores del modelo, caché, cola, tablero y facturas a cero
docker compose stop           # parar conservando los datos
docker compose start          # volver a arrancar
docker compose down -v        # borrar contenedores y volúmenes (historial de Prefect)
```

Si vas a hacer el Ejercicio 3, deja el entorno en marcha.

## Si algo falla

| Síntoma | Qué hacer |
|---|---|
| `service "lab" is not running` | `docker compose up -d` |
| El run no aparece en Prefect | `docker compose exec lab env \| grep PREFECT_API_URL` |
| Falta `OPENAI_API_KEY` o error 401 | Revisa `.env` y `docker compose up -d --force-recreate lab worker` |
| `IndentationError` / `NameError` en `mi_lote.py` | 4 espacios de sangría y en su hueco; compara con `lab/solucion/mi_lote.py` |
| El relanzamiento con caché llama al modelo | Faltó `--cache`, o se ejecutó `reset.sh` entre medias |
| `port is already allocated` | Para lo que use ese puerto (p. ej. la sesión 1) |
| 429 real del proveedor | Espera un minuto y repite |
| `failed to connect to the docker API` | Docker Desktop no está arrancado: sección 0 |
| Un cambio recién guardado no se aplica (p. ej. `--reintentos 4` y ningún «Retry» en el log) | El contenedor ve el fichero viejo (aviso de la sección 0). Compara `docker compose exec lab md5sum /lab/flows/mi_lote.py` con `md5sum lab/flows/mi_lote.py` y, si no coinciden, `docker compose restart lab`. Me pasó dos veces el 22-12-2026: una se arregló sola a los pocos segundos y la otra no, tras 2 minutos, hasta reiniciar `lab` |
