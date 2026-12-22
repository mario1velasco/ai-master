"""Aplicación Celery de la sesión: broker y resultados en Redis.

Tareas:
  procesar(i)   -> una casilla del tablero (Ejemplos 3 y 4, chord)
  extraer(texto) -> llama al modelo de OpenAI (paso a paso de rate_limit)
  informe(res)  -> callback del chord: se ejecuta una vez, al terminar todas
"""
import os
import signal
import socket
import sys
import time

import redis
from celery import Celery

sys.path.insert(0, "/lab")
from comun import REDIS_URL  # noqa: E402
import llm  # noqa: E402

ACKS_LATE = os.environ.get("ACKS_LATE", "0") == "1"

app = Celery("tareas", broker=f"{REDIS_URL}/0", backend=f"{REDIS_URL}/1")
app.conf.update(
    task_track_started=True,
    worker_prefetch_multiplier=1,         # cada proceso reserva solo el mensaje que ejecuta
    task_acks_late=ACKS_LATE,             # 0: confirma al empezar · 1: confirma al terminar
    task_reject_on_worker_lost=ACKS_LATE,
    broker_transport_options={            # valores de DEMO (por defecto: 3600 s y ~100 s)
        "visibility_timeout": 20,
        "unacked_restore_interval": 5,
        "unacked_restore_throttle": 1,
    },
    worker_send_task_events=True,
    task_send_sent_event=True,
    timezone="Europe/Madrid",
)

r = redis.Redis.from_url(f"{REDIS_URL}/2", decode_responses=True)   # estado del tablero
NOMBRE = os.environ.get("WORKER_NOMBRE") or socket.gethostname()


@app.task(bind=True)
def procesar(self, i: int, segundos: float = 1.0, veneno: int | None = None) -> dict:
    clave = f"tablero:casilla:{i}"
    ejecuciones = r.hincrby(clave, "ejecuciones", 1)
    r.hset(clave, mapping={"estado": "proceso", "worker": NOMBRE, "inicio": time.time()})
    if veneno == i and ejecuciones == 1:
        os.kill(os.getpid(), signal.SIGKILL)       # plan B del Ejemplo 4: el proceso muere aquí
    time.sleep(segundos)
    r.hset(clave, mapping={"estado": "hecha", "fin": time.time()})
    total = round(100 + (i * 137) % 1900 + (i % 7) * 0.45, 2)
    return {"i": i, "total": total, "estado": "revisar" if total >= 1000 else "OK"}


@app.task
def informe(resultados: list[dict]) -> dict:
    res = {
        "facturas": len(resultados),
        "importe_total": round(sum(x["total"] for x in resultados), 2),
        "ok": sum(x["estado"] == "OK" for x in resultados),
        "revisar": sum(x["estado"] == "revisar" for x in resultados),
        "generado_por": NOMBRE,
        "hora": time.strftime("%H:%M:%S"),
    }
    r.hset("tablero:informe", mapping=res)
    return res


@app.task(bind=True, max_retries=20, rate_limit=os.environ.get("RATE_EXTRAER") or None)
def extraer(self, texto: str) -> dict:
    try:
        return llm.extraer(texto)
    except llm.ErrorLLM as e:
        if e.codigo in (429, 503):
            # 429: respetamos Retry-After · 503: el modelo está saturado
            raise self.retry(countdown=e.reintentar_en)
        raise
