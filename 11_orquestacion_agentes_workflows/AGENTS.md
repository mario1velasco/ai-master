# AGENTS.md — Módulo "Orquestación de agentes y workflows"

## De qué va este curso

Esta carpeta contiene los materiales y ejercicios del módulo **11 · Orquestación de agentes y workflows** (Tema 11), parte del [Máster en Ingeniería de Automatización con IA Agéntica](https://www.ebiseducation.com/landing-master-en-ingenieria-de-automatizacion-con-ia-agentica) de EBIS Business Techschool.

El tema pasa de construir **un agente** a **coordinar varios servicios** para automatizar un proceso de negocio: un workflow con un esqueleto determinista y la IA solo donde aporta, y agentes cuando el camino no se puede dibujar. La herramienta de la primera sesión es **n8n**, autoalojado con Docker.

Caso de la sesión 1: **EBIS Facturas**. Un departamento de contabilidad recibe facturas como texto libre; un workflow las recibe por webhook, extrae los datos con un LLM, las valida y clasifica con reglas (OK, revisar o rechazar), las registra en una API que hace de ERP y avisa por email.

## Estructura de la carpeta

- `clase_01_workflow_n8n/`: sesión 1 — workflows multiservicio con n8n: de un script a un workflow, los cinco disparadores (manual, programado, webhook, sondeo y otro workflow), qué es orquestar y qué es una iPaaS (Zapier, Make, n8n), los niveles de autonomía del 0 (reglas) al 4 (agente orquestador), n8n con Docker Compose, nodos, items, expresiones, credenciales y ejecuciones, el workflow de facturas con IA nodo a nodo, robustez (reintentos, Error Workflow, sub-workflows, informe diario), nodos de IA y AI Agent, y los límites de n8n. Tiene:
  - `Diapositivas Tema 11 - Sesión 1.pdf`: la teoría (79 diapositivas). El índice anuncia «Cierre y deberes», pero no hay diapositivas de ese bloque.
  - `Ejercicios/`: los dos enunciados de la sesión:
    - `Enunciado Ejercicio 0 - Desplegar el entorno de n8n.pdf`: desplegar el entorno, crear las credenciales y un primer workflow sin IA (Edit Fields → HTTP Request → Send Email).
    - `Enunciado - Ejercicio 1. Workflow de facturas con IA.pdf`: el workflow completo (Webhook → Information Extractor → IF → consultar proveedor → Switch → registrar en la API → email → Respond to Webhook) y publicarlo.
    - `Enunciado - Ejercicio 0.Desplegar el entorno de n8n/`: el material del entorno (`ebis-n8n/` y `ebis-facturas/`, ver la sección siguiente) y `0_desplegar_n8n.pdf`, una **copia idéntica** del enunciado del ejercicio 0.
  - `explicacion-11.md`: explicación didáctica de la sesión (automatizar procesos, niveles de autonomía, n8n por dentro, el tutorial de facturas, robustez y límites, y los dos ejercicios).
  - Cada PDF tiene al lado su `.md` con el mismo nombre, pasado con la skill any-to-any (mismo texto; en las diapositivas se quitaron los pies `www.ebiseducation.com` y el texto de las capturas y diagramas no está: van como comentario `<!-- imagen: … -->`).

Las siguientes sesiones irán en carpetas `clase_NN_…/` cuando se den.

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

## Cómo ejecutar el entorno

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

## Reglas al trabajar en esta carpeta

- Los workflows de n8n viven en el volumen `n8n_data` de Docker, no en ficheros del repo. Si el usuario quiere guardar uno, se exporta a JSON desde el editor; las credenciales no viajan en ese JSON (el nodo solo guarda una referencia), y no deben añadirse a mano.
- No hace falta modificar el código de la API ni el `docker-compose.yml` para los ejercicios. Si se cambia la API, hay que repetir el `docker build`.
- La clave de la API (`ebis-demo-2026`) y la de Postgres (`ebis`) son de demostración y vienen en el material; la clave del LLM es del usuario: no se escribe en ningún fichero ni se muestra.
- Si el usuario pide ayuda con un ejercicio, guíale; no lo resuelvas entero salvo que lo pida explícitamente.
- Código Python de la API: carga antes la skill `python-developer` (regla de la raíz de `ebis`), respetando lo que ya hace la carpeta (`uv`, layout `src/`).

## Documentación de cada sesión

- **Lee siempre el `.md` en lugar del PDF.** Cada PDF tiene al lado un `.md` con el mismo nombre y el mismo texto: es más rápido de leer y de buscar. Abre el PDF solo si hace falta ver algo que el `.md` no tiene (una imagen, una captura o un esquema) o para comprobar una duda del `.md`.
- **`explicacion-11.md`** (uno por sesión, en su carpeta): explicación didáctica de la sesión (PDFs de la carpeta + el código del entorno), en lenguaje sencillo, centrada en la idea principal y sin dar nada por sabido. Pensada para que la lea un humano (Mario). Todo lo que afirma debe venir de los PDF o del código real; los ejemplos propios se marcan como *ilustrativos* y los resultados de ejecutar algo se marcan «en mi máquina» con la fecha.
- No adelantes en un `explicacion-11.md` contenido de sesiones que aún no se han dado en clase.

## Mantenimiento de la documentación

Cada vez que modifiques algo en esta carpeta (código, materiales, estructura), comprueba si este `AGENTS.md` o algún `explicacion-11.md` se ha quedado desactualizado y actualízalo en el mismo cambio.

- Si el cambio es puntual (un dato, un ejercicio resuelto, un fichero nuevo), edita solo esas líneas.
- Si llega una sesión nueva, sí merece la pena replantear la sección afectada.
- Si no hay nada que actualizar, no toques los docs "porque sí".
