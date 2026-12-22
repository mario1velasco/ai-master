# Ejercicio 2 · Comandos, en orden

Chuleta para desplegar el entorno de la sesión 2 y hacer el Ejercicio 2 (Prefect). Los pasos y resultados esperados salen de `practicas/2_pipeline_prefect.pdf`; la sección 0 es de mi máquina.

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

---

## Parte 2 · Tu pipeline con `.map()`

Edita `lab/flows/mi_lote.py`: sustituye `resumen = {}` por las cinco líneas del enunciado (con 4 espacios de sangría). Después:

```bash
./scripts/lab.sh python flows/mi_lote.py
```

Esperado: `Lote terminado: {'OK': 4, 'revisar': 5, 'rechazar': 1} · coste LLM 0.00… $`; 32 task runs; artifacts `mi-lote` y `mi-lote-resumen`.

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
