# EBIS · Tema 11 · Sesión 2 · Pipelines (Prefect) y colas (Celery)

Material de los Ejercicios 2 (Prefect) y 3 (Celery). Sigue los pasos del enunciado en PDF.

Entorno completo de la sesión en un único Docker Compose. Las extracciones usan la API real de OpenAI (`gpt-5.4-mini` por defecto):

```bash
cp .env.example .env      # y poner tu OPENAI_API_KEY; el .env no se comparte ni se sube a git
```

Para las demos de errores, `lab/llm.py` puede inyectar fallos **antes** de llamar a OpenAI (no gastan tokens): `scripts/caos.sh on` (30 % de 503) y `scripts/limite.sh 5` (límite simulado de 5 peticiones por segundo).

| Servicio | Puerto | Función |
|---|---|---|
| `prefect-server` | 4200 | API e interfaz web de Prefect 3.9 |
| `redis` | 6379 | Broker y resultados de Celery |
| `api` | 8000 | EBIS Facturas API (se construye desde `../ebis-facturas`) |
| `lab` | — | Contenedor donde se ejecutan los flows y los scripts (`./scripts/lab.sh …`) |
| `worker` | — | Workers de Celery (`./scripts/workers.sh N [procesos] [late]`) |
| `flower` | 5555 | Monitor de Celery |
| `tablero` | 8090 | Tablero visual de la cola |

```bash
docker compose up -d --build
./scripts/lab.sh python flows/e1_ventas.py --paralelo
docker compose down          # parar (añadir -v para borrar también el historial)
```

Estructura:

```
ebis-pipelines/
├── docker-compose.yml
├── .env.example                 plantilla del .env con la clave de OpenAI
├── scripts/                     atajos desde WSL: lab.sh, workers.sh, caos.sh, limite.sh, reset.sh
└── lab/
    ├── Dockerfile               Prefect 3.9.6 + Celery 5.7 + Flower 2.2
    ├── comun.py                 URLs y generador del lote de facturas
    ├── llm.py                   llamada a OpenAI, contadores de coste y fallos inyectados
    ├── flows/                   e1_ventas.py · lote_facturas.py · e4_evento.py (clase)
    │                            mi_lote.py · mi_deployment.py (Ejercicio 2, para completar)
    ├── solucion/                solución de mi_lote.py y mi_deployment.py
    ├── cola/tareas.py           aplicación Celery
    ├── tablero/                 tablero web de la cola
    └── scripts/                 panel.py · lanzar.py · ritmo.py · emitir_evento.py
```
