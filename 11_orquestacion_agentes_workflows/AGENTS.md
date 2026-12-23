# AGENTS.md — Módulo "Orquestación de agentes y workflows"

## De qué va este curso

Esta carpeta contiene los materiales y ejercicios del módulo **11 · Orquestación de agentes y workflows** (Tema 11), parte del [Máster en Ingeniería de Automatización con IA Agéntica](https://www.ebiseducation.com/landing-master-en-ingenieria-de-automatizacion-con-ia-agentica) de EBIS Business Techschool.

El tema pasa de construir **un agente** a **coordinar varios servicios** para automatizar un proceso de negocio: un workflow con un esqueleto determinista y la IA solo donde aporta, y agentes cuando el camino no se puede dibujar. La herramienta de la primera sesión es **n8n**, autoalojado con Docker.

Caso de la sesión 1: **EBIS Facturas**. Un departamento de contabilidad recibe facturas como texto libre; un workflow las recibe por webhook, extrae los datos con un LLM, las valida y clasifica con reglas (OK, revisar o rechazar), las registra en una API que hace de ERP y avisa por email.

La sesión 2 pasa del lienzo al código con el mismo caso, ahora en **lote nocturno** (40 facturas cada noche): pipelines y DAG con **Prefect** (flows, tasks, `.submit()`, `.map()`, reintentos, caché, artifacts, deployments y automations) y colas de tareas con **Celery** sobre **Redis** (workers, Flower, ack temprano y tardío, idempotencia, `rate_limit`, chord). Idea de la sesión: «Prefect cuando importa el proceso; Celery cuando importa el caudal».

La sesión 3 pasa de orquestar pasos a orquestar **agentes**: sistemas multiagente (contexto aislado, los cinco patrones de Anthropic, cuándo no usar varios agentes), caché de prompt, **Claude Code** como orquestador (subagentes, hooks, modo headless), Git para aislar agentes (worktrees, ramas, issues, pull requests, conflictos), el **Claude Agent SDK** (`query()`, `ClaudeAgentOptions`, `can_use_tool`, `ClaudeSDKClient`, `asyncio`, `AgentDefinition`, hooks como funciones) y el flujo **«planes + oleadas»** (Arquitecto Opus → plan semilla → Planificador Sonnet → contratos atómicos → workers Haiku → gate y un commit por tarea → merge o PR). Todo se ve en **EBIS Agents**, un panel web hecho con el SDK.

## Estructura de la carpeta

- `clase_01_workflow_n8n/`: sesión 1 — workflows multiservicio con n8n: de un script a un workflow, los cinco disparadores (manual, programado, webhook, sondeo y otro workflow), qué es orquestar y qué es una iPaaS (Zapier, Make, n8n), los niveles de autonomía del 0 (reglas) al 4 (agente orquestador), n8n con Docker Compose, nodos, items, expresiones, credenciales y ejecuciones, el workflow de facturas con IA nodo a nodo, robustez (reintentos, Error Workflow, sub-workflows, informe diario), nodos de IA y AI Agent, y los límites de n8n. Tiene:
  - `Diapositivas Tema 11 - Sesión 1.pdf`: la teoría (79 diapositivas). El índice anuncia «Cierre y deberes», pero no hay diapositivas de ese bloque.
  - `Ejercicios/`: los dos enunciados de la sesión:
    - `Enunciado Ejercicio 0 - Desplegar el entorno de n8n.pdf`: desplegar el entorno, crear las credenciales y un primer workflow sin IA (Edit Fields → HTTP Request → Send Email).
    - `Enunciado - Ejercicio 1. Workflow de facturas con IA.pdf`: el workflow completo (Webhook → Information Extractor → IF → consultar proveedor → Switch → registrar en la API → email → Respond to Webhook) y publicarlo.
    - `Enunciado - Ejercicio 0.Desplegar el entorno de n8n/`: el material del entorno (`ebis-n8n/` y `ebis-facturas/`, ver la sección siguiente) y `0_desplegar_n8n.pdf`, una **copia idéntica** del enunciado del ejercicio 0.
  - `explicacion-11.md`: explicación didáctica de la sesión (automatizar procesos, niveles de autonomía, n8n por dentro, el tutorial de facturas, robustez y límites, y los dos ejercicios).
  - Cada PDF tiene al lado su `.md` con el mismo nombre, pasado con la skill any-to-any (mismo texto; en las diapositivas se quitaron los pies `www.ebiseducation.com` y el texto de las capturas y diagramas no está: van como comentario `<!-- imagen: … -->`).

- `clase_02_pipelines_colas_prefect_celery/`: sesión 2 — pipelines de datos (ETL/ELT, batch y streaming), grafos y DAG (orden topológico, niveles, ruta crítica, DAG estático y dinámico), Prefect (flows, tasks, estados, futures, `.map()`, arquitectura servidor/código), el tutorial del lote de facturas (reintentos con espera exponencial, caché `INPUTS + TASK_SOURCE`, artifacts, deployments con `serve` o work pool + worker, eventos y automations), Celery (productor/cola/consumidor, broker, result backend, concurrencia `-c`, Flower, routing por colas, beat, patrón API + cola) y robustez (ack temprano y tardío, garantías de entrega, idempotencia, reintentos, `rate_limit`, canvas chain/group/chord, cómo combinar Prefect y Celery, límites en producción). Tiene:
  - `Tema11_S2_Pipelines_Prefect_Celery.pdf` (81 diapositivas) y su `.md`, pasado con la skill any-to-any (mismo criterio que la sesión 1: sin los pies `www.ebiseducation.com`; las capturas y diagramas van como comentario `<!-- imagen: … -->` y sus rótulos como texto).
  - `practicas/`: los enunciados `2_pipeline_prefect.pdf` (Ejercicio 2: desplegar Prefect y completar `mi_lote.py` y `mi_deployment.py`) y `3_colas_celery.pdf` (Ejercicio 3: escalar workers, matar uno con ack temprano y tardío, y un chord; no se escribe código), y el entorno `ebis-pipelines/` + `ebis-facturas/` (ver «El entorno de código (sesión 2)»). Los enunciados no tienen `.md`.
  - `explicacion.md`: explicación didáctica de la sesión y de los ejercicios 2 y 3.
  - `comandos-ejercicio-2.md`: chuleta con todos los comandos del Ejercicio 2, en orden, y en cada parte hecha el código escrito, qué hace y lo que salió «en mi máquina». Incluye cómo arrancar Docker Desktop en la máquina de Mario (solo hay Docker Desktop, sin servicio `docker` del sistema) y el arreglo si no arranca por falta de *watches* de inotify (VS Code los agota).
  - `comandos-ejercicio-3.md`: chuleta del Ejercicio 3 (Celery), con bloques listos para pegar (cada uno con su `cd`), y en cada parte hecha qué hace y lo que salió «en mi máquina» (escalar 1→3 workers, ack temprano/tardío, chord). Incluye un comando para medir el último lote con el resumen del tablero (`localhost:8090/estado`) y el aviso de que el tablero pinta en rojo «perdida» también las casillas que con ack tardío solo están esperando.
- `clase_03_orquestar_agentes_claude_agent_sdk/`: sesión 3 — de un agente a varios (ventana de contexto, sistema multiagente, contexto aislado), patrones de orquestación (por código o por LLM; encadenamiento, enrutamiento, paralelización y votación, orquestador-trabajadores, evaluador-optimizador; coste y cuándo no usar varios agentes), caché de prompt, Claude Code como orquestador (subagentes integrados y en `.claude/agents/`, la tool `Agent`, paralelo y segundo plano, `SendMessage`, hooks y `settings.json`, headless), Git (worktrees, ramas, issues, PR, conflictos), Claude Agent SDK y EBIS Agents, el flujo planes + oleadas (roles, plan semilla, contratos atómicos, contexto mínimo y el umbral de 100k de Haiku, `STATE.md`, gate, verificación, escalar con varias issues) y riesgos. Tiene:
  - `Tema11_S3_Orquestar_Agentes.pdf` (88 diapositivas) y su `.md`, pasado con la skill any-to-any (mismo criterio que las sesiones 1 y 2; las 5 portadas de sección van en bloques `<!-- transcripcion -->` y dos textos que el PDF duplicaba letra a letra, «No hace» y la fila de Haiku por encima de 100k, se recuperaron del segundo lector).
  - `Practica_4/`: el enunciado `4_repositorio_ebis_agents.pdf` (Ejercicio 4: crear `mi-proyecto` con `uv`, subirlo a GitHub con `git` y `gh`, y lanzar EBIS Agents sobre él) y el material `ebis-agents/` (ver «El material de código (sesión 3)»).
  - `Practica_5/`: el enunciado `5_plan_issue_ebis_agents.pdf` (Ejercicio 5: diseñar con `/plan`, publicar el plan como issue, despacharla desde EBIS Agents y cerrar con un PR). Usa el mismo `ebis-agents/` de la práctica 4. Los enunciados no tienen `.md`.
  - `explicacion.md`: explicación didáctica de la sesión y de los ejercicios 4 y 5.
  - `comandos-ejercicio-4.md`: chuleta del Ejercicio 4, con bloques listos para pegar y lo que salió «en mi máquina». El proyecto del ejercicio no está en `~/mi-proyecto` sino en `~/ebis-orquestacion-ejercicio-4-repo-agentes`, **fuera de `~/ebis`**, porque es un repositorio git aparte con su propio GitHub privado (`mario1velasco/ebis-orquestacion-ejercicio-4-repo-agentes`). El paquete Python sigue siendo `mi-proyecto` (`src/mi_proyecto/`), así que los comandos de los PDF 4 y 5 valen tal cual. El material se usa desde `Practica_4/ebis-agents`, no desde `~/ebis-agents`. El panel choca en el puerto 8000 con el contenedor `api` de la sesión 2: hay que parar ese entorno (`docker compose stop`) o usar `--puerto 8010`.
  - `Practica_4/ebis-agents/.env` (de `.env.example`, ignorado por git, `chmod 600`): `ANTHROPIC_API_KEY` (la API key de la universidad, para usarla en vez de la suscripción) más `ANTHROPIC_API_KEY_2` y `_3`, de reserva. Claude Code solo lee `ANTHROPIC_API_KEY`. Las pega Mario: no se escriben ni se muestran. El panel no lee `.env` por sí mismo: se lanza en una subshell exportando solo esa variable (el comando está en la chuleta), así la clave no llega al resto de Claude Code. La cuenta Personal del panel (`/api/estado`) dice `API key (ANTHROPIC_API_KEY)` o `Suscripción Pro`, pero solo después de arrancar el primer agente; antes dice «Tu sesión de Claude Code».

## El entorno de código (sesión 1)

Está en `clase_01_workflow_n8n/Ejercicios/Enunciado - Ejercicio 0.Desplegar el entorno de n8n/`. Son dos carpetas hermanas que **deben quedarse al mismo nivel** (en los enunciados aparecen dentro de `ebis-sesion-1/`):

| Carpeta | Qué es |
|---|---|
| `ebis-n8n/` | El entorno Docker: `docker-compose.yml` con cuatro servicios, `init/facturas_table.sql` (crea la tabla `facturas` en Postgres) y `scripts/` (`factura.sh` envía facturas de prueba a un webhook; `reset.sh` vacía Postgres, Mailpit y las facturas de la API) |
| `ebis-facturas/` | **EBIS Facturas API**: una API REST con FastAPI y Pydantic que simula el ERP; guarda en SQLite (en el volumen `api_data`). Tiene su `Dockerfile`, su `pyproject.toml` con `uv` y tests (`tests/test_api.py`) |

Los cuatro servicios:

| Servicio | Desde el navegador | Desde n8n |
|---|---|---|
| n8n | http://localhost:5678 | — |
| Mailpit (correo de pruebas) | http://localhost:8025 | host `mailpit`, puerto `1025`, sin SSL |
| EBIS Facturas API | http://localhost:8000/docs | `http://api:8000`, cabecera `X-API-Key: ebis-demo-2026` |
| Postgres | localhost:5432 | host `postgres`, base de datos, usuario y contraseña `ebis` |

**Desde n8n nunca se usa `localhost`**: dentro de un contenedor es el propio contenedor. Se usa el nombre del servicio de Compose.

La API: `GET /health` (sin clave); `POST /facturas` (registra o actualiza por número); `GET /facturas` (filtros `estado` y `fecha`); `GET /facturas/{numero}`; `GET /facturas/resumen`; `POST /facturas/validar`; `GET /proveedores/{cif}` (404 si no está dado de alta); `DELETE /facturas`. Acepta la fecha en `dd/mm/aaaa` o `aaaa-mm-dd`; si el cuerpo no cumple el modelo, responde 422. El maestro de proveedores trae cuatro: `B12345678` Suministros Levante SL, `B87654321` Papelería Central SL y `A11223344` Servicios Cloud Iberia SA (homologados) y `B99887766` Consultoría Norte SL (**no** homologado).

**Diferencias entre las diapositivas y el código** (manda el código):
- Las diapositivas enseñan `api` con `build: ../ebis-facturas` y `docker compose up -d --build`. El `docker-compose.yml` real usa `image: ebis-facturas-api` con `pull_policy: never`: la imagen **se construye antes** con `docker build`, como dicen el README y el ejercicio 0.
- Las diapositivas citan una carpeta `workflows/` en `ebis-n8n/` que no existe en el material.
- El tutorial de las diapositivas guarda la factura con un nodo **Postgres**; el ejercicio 1 la **registra en la API** (`POST /facturas`) y antes consulta el proveedor.

## El entorno de código (sesión 2)

Está en `clase_02_pipelines_colas_prefect_celery/practicas/`. Dos carpetas hermanas que **deben quedarse al mismo nivel** (en los enunciados aparecen dentro de `ebis-sesion-2/`): el servicio `api` se construye con `build: ../ebis-facturas`.

| Carpeta | Qué es |
|---|---|
| `ebis-pipelines/` | Un único Docker Compose (proyecto `ebis-s2`) con siete servicios; `lab/` (código montado en los contenedores), `scripts/` (atajos de shell) y `.env.example` |
| `ebis-facturas/` | La EBIS Facturas API, **idéntica** a la copia de la sesión 1 |

| Servicio | Puerto | Qué es |
|---|---|---|
| `prefect-server` | 4200 | API e interfaz de Prefect 3.9.6 (SQLite en el volumen `prefect_data`) |
| `api` | 8000 | EBIS Facturas API |
| `lab` | — | Imagen `ebis-s2-lab` (Prefect 3.9.6 + Celery 5.7 + Flower 2.2 + OpenAI); `sleep infinity`, se usa con `./scripts/lab.sh …`. La caché de Prefect vive en el volumen `lab_home` |
| `redis` | 6379 | Broker (db 0) y result backend (db 1) de Celery; estado del tablero (db 2); contadores y fallos inyectados del LLM (db 3) |
| `worker` | — | Workers de Celery (`celery -A tareas worker -c ${WORKER_C} -E`, `ACKS_LATE` por variable) |
| `flower` | 5555 | Monitor de Celery |
| `tablero` | 8090 | Tablero web de la cola (una casilla por tarea) |

Dentro de la red de Docker se usan los nombres de servicio (`prefect-server`, `api`, `redis`), nunca `localhost`. `PREFECT_API_URL=http://prefect-server:4200/api` en `lab` es lo que hace que los runs salgan en la interfaz; los enlaces de los logs llevan `prefect-server` y en el navegador hay que cambiarlo por `localhost`.

Ficheros de `lab/`:
- `llm.py`: extracción con OpenAI y salida estructurada (`Factura`, pydantic), `max_retries=0` (los reintentos los deciden Prefect o Celery), contadores de peticiones y coste en Redis y **fallos inyectados antes de llamar a OpenAI** (no gastan tokens): `caos.sh on [tasa]` (503) y `limite.sh N` (429 por encima de N pet/s).
- `comun.py`: URLs y `generar_lote(n, cambiar)`, lote determinista (semilla 2026): cada 9.ª factura sin CIF y cada 13.ª con el total descuadrado (se rechazan); las de 1.000 € o más, a revisar.
- `flows/`: `e1_ventas.py` (Ejemplo 1), `lote_facturas.py` y `e4_evento.py` (demos de clase); `mi_lote.py` y `mi_deployment.py` (**Ejercicio 2, para completar**); `solucion/` tiene la solución de esos dos.
- `cola/tareas.py`: la app Celery (`procesar`, `informe` para el chord, `extraer` con `self.retry`); `scripts/`: `lanzar.py` (productor), `panel.py` (panel del LLM), `emitir_evento.py`, `ritmo.py`; `tablero/`.

Scripts (desde `ebis-pipelines/`): `lab.sh` (ejecuta en `lab`), `workers.sh N [procesos] [late]`, `caos.sh on|off`, `limite.sh N`, `reset.sh [todo]` (borra facturas, caché de Prefect y Redis; con `todo`, también los volúmenes).

**Diferencias entre las diapositivas y el código** (manda el código; los enunciados coinciden con el código):
- Las diapositivas usan lotes de 40 facturas y demos de 60 tareas; el Ejercicio 2 usa `n=10` (deployment con `n=5`) y el Ejercicio 3, 30 tareas.
- La diapositiva de puesta en marcha arranca solo `redis worker flower tablero`; los ejercicios levantan todo con `docker compose up -d --build`.
- Los proveedores de `comun.py` no coinciden con el maestro de la API: `B99887766` es aquí «Transportes del Ebro SL» y `B55667788` y `B44556677` no están dados de alta. No afecta: el pipeline no consulta `/proveedores`.

## Cómo ejecutar el entorno (sesión 1)

Requisitos: Docker con Compose v2 y los puertos 5678, 8025, 1025, 5432 y 8000 libres. En Windows, desde WSL. El ejercicio 1 necesita además una clave de OpenAI (o de un proveedor compatible, como OpenRouter) guardada **como credencial dentro de n8n**, no en ficheros.

```bash
cd "clase_01_workflow_n8n/Ejercicios/Enunciado - Ejercicio 0.Desplegar el entorno de n8n"
cd ebis-facturas && docker build -t ebis-facturas-api .   # una vez, o si cambia el código de la API
cd ../ebis-n8n && docker compose up -d                    # arrancar los cuatro servicios
docker compose ps                                         # los cuatro en «running»
./scripts/factura.sh ok test ejercicio-facturas           # factura de prueba a la Test URL
./scripts/factura.sh revisar "" ejercicio-facturas        # a la Production URL (workflow publicado)
./scripts/reset.sh                                        # vaciar Postgres, Mailpit y la API
docker compose stop                                       # parar conservando los datos
docker compose down -v                                    # borrar también los volúmenes (cuenta, credenciales y workflows)
```

`factura.sh` acepta `ok`, `revisar`, `rechazar` o `no-homologado`; el segundo argumento `test` usa `/webhook-test/` y vacío (`""`) usa `/webhook/`; el tercero es la ruta del webhook (por defecto `facturas`).

Los tests de la API, en su carpeta y con `uv` (el grupo `dev` se instala por defecto): `uv run pytest`.

## Cómo ejecutar el entorno (sesión 2)

Requisitos: Docker con Compose v2, los puertos 4200, 5555, 6379, 8000 y 8090 libres (el entorno de la sesión 1 usa el 8000: pararlo antes) y una clave de OpenAI u OpenRouter en `ebis-pipelines/.env` (copiado de `.env.example`; con OpenRouter, `OPENAI_BASE_URL` y `OPENAI_MODEL=openai/gpt-5.4-mini`).

```bash
cd clase_02_pipelines_colas_prefect_celery/practicas/ebis-pipelines
cp .env.example .env                                   # y poner la clave
docker compose up -d --build                           # siete servicios en «Up»
./scripts/lab.sh python flows/e1_ventas.py --paralelo  # Ejemplo 1
./scripts/lab.sh python flows/mi_lote.py [--reintentos 4] [--cache] [--cambiar 1]   # Ejercicio 2
./scripts/lab.sh python flows/mi_deployment.py         # se queda sirviendo el deployment (Ctrl+C)
./scripts/workers.sh 3 2 late && ./scripts/lab.sh python scripts/lanzar.py 30 --segundos 3   # Ejercicio 3
./scripts/reset.sh                                     # contadores, caché, cola, tablero y facturas a cero
docker compose down [-v]                               # parar (con -v borra el historial de Prefect)
```

## El material de código (sesión 3)

`clase_03_orquestar_agentes_claude_agent_sdk/Practica_4/ebis-agents/` es EBIS Agents: un panel web (FastAPI, http://localhost:8000) que lanza agentes del Claude Agent SDK sobre **otro** repositorio git. Los enunciados lo descomprimen en `~/ebis-agents` y el repositorio de prácticas es `~/mi-proyecto`, los dos **fuera de este repo**.

| Ruta | Qué es |
|---|---|
| `sdk/ebis_agents.py` | El programa (~1.300 líneas): un `ClaudeSDKClient` por agente con `permission_mode="dontAsk"`, `max_turns=25` y `max_budget_usd=1.00`; hooks `PreToolUse` (bloquea `rm`, rutas fuera de la carpeta y ficheros fuera del contrato), `PostToolUse`, `SubagentStart` y `SubagentStop`; semáforo de 4 agentes; el despacho de issues (worktree `feat/issue-N`, Planificador con salida JSON, workers, gate, un commit por contrato, un reintento con más effort, merge `--no-ff` o PR con `Closes #N`) |
| `sdk/ebis_agents.html`, `sdk/ebis_agents_ayuda.html` | Las páginas del panel |
| `scripts/ebis_agents.sh` | `real` / `mock` / `limpiar` sobre la carpeta del repositorio; crea el worktree `.claude/worktrees/ebis-agents` (rama `worktree-ebis-agents`) desde el último commit de la rama actual |
| `reglas/` | El quality gate que se copia a cada issue: `scripts/gate.sh` (ruff, basedpyright estricto y pytest; termina en `GATE: PASS`/`FAIL`), `ruff.strict.toml` y `pyrightconfig.strict.json` |
| `para_tu_repo/` | Lo que se copia en `mi-proyecto`: `CLAUDE.md`, la skill `/plan` (el Arquitecto) y `plan/TODO.md` |
| `mock/` | Lo que «escriben» los agentes en modo simulación |

- Los agentes usan **la sesión de Claude Code del usuario** (su suscripción): `ANTHROPIC_API_KEY` tiene que estar vacía o se cobrarían por API. Con agentes reales solo se usa la cuenta «Personal»; «Trabajo» y «API EBIS» y la rotación de cuentas solo existen en `mock`.
- `./scripts/ebis_agents.sh mock <repo>` lo arranca en simulación, sin modelo ni coste.
- Hace falta `gh` con sesión (`gh auth login`) para la vista de issues y para abrir el PR.

## Reglas al trabajar en esta carpeta

- Los workflows de n8n viven en el volumen `n8n_data` de Docker, no en ficheros del repo. Si el usuario quiere guardar uno, se exporta a JSON desde el editor; las credenciales no viajan en ese JSON (el nodo solo guarda una referencia), y no deben añadirse a mano.
- No hace falta modificar el código de la API ni el `docker-compose.yml` para los ejercicios. Si se cambia la API, hay que repetir el `docker build` (en la sesión 2, `docker compose up -d --build`).
- Sesión 2: en el Ejercicio 2 solo se editan `lab/flows/mi_lote.py` y `lab/flows/mi_deployment.py`; `lab/` está montada en los contenedores, así que los cambios se aplican en la siguiente ejecución sin reconstruir. **Pero** en la máquina de Mario (Docker Desktop en Linux) el contenedor puede seguir viendo el fichero viejo tras guardarlo (el editor lo reemplaza por otro con el mismo nombre): antes de ejecutar, comparar `docker compose exec lab md5sum /lab/flows/<fichero>` con el del anfitrión y, si no coinciden, `docker compose restart lab`. La clave del LLM va solo en `ebis-pipelines/.env` (está en `.gitignore`): no se muestra ni se copia a otro sitio.
- La clave de la API (`ebis-demo-2026`) y la de Postgres (`ebis`) son de demostración y vienen en el material; la clave del LLM es del usuario: no se escribe en ningún fichero ni se muestra.
- Si el usuario pide ayuda con un ejercicio, guíale; no lo resuelvas entero salvo que lo pida explícitamente.
- Código Python de la API: carga antes la skill `python-developer` (regla de la raíz de `ebis`), respetando lo que ya hace la carpeta (`uv`, layout `src/`).

## Documentación de cada sesión

- **Lee siempre el `.md` en lugar del PDF.** Cada PDF tiene al lado un `.md` con el mismo nombre y el mismo texto: es más rápido de leer y de buscar. Abre el PDF solo si hace falta ver algo que el `.md` no tiene (una imagen, una captura o un esquema) o para comprobar una duda del `.md`.
- **`explicacion-11.md`** (sesión 1) y **`explicacion.md`** (sesiones 2 y 3), uno por sesión y en su carpeta: explicación didáctica de la sesión (PDFs de la carpeta + el código del entorno), en lenguaje sencillo, centrada en la idea principal y sin dar nada por sabido. Pensada para que la lea un humano (Mario). Todo lo que afirma debe venir de los PDF o del código real; los ejemplos propios se marcan como *ilustrativos* y los resultados de ejecutar algo se marcan «en mi máquina» con la fecha.
- No adelantes en una explicación contenido de sesiones que aún no se han dado en clase.

## Mantenimiento de la documentación

Cada vez que modifiques algo en esta carpeta (código, materiales, estructura), comprueba si este `AGENTS.md` o algún `explicacion-11.md` se ha quedado desactualizado y actualízalo en el mismo cambio.

- Si el cambio es puntual (un dato, un ejercicio resuelto, un fichero nuevo), edita solo esas líneas.
- Si llega una sesión nueva, sí merece la pena replantear la sección afectada.
- Si no hay nada que actualizar, no toques los docs "porque sí".
