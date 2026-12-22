"""Tablero web de la cola: una casilla por tarea, coloreada por el worker que la procesó."""
import json
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import redis

REDIS_URL = os.environ.get("REDIS_URL", "redis://redis:6379")
r = redis.Redis.from_url(f"{REDIS_URL}/2", decode_responses=True)
broker = redis.Redis.from_url(f"{REDIS_URL}/0", decode_responses=True)
HTML = open(os.path.join(os.path.dirname(__file__), "index.html"), encoding="utf-8").read()


def estado() -> dict:
    cfg = r.hgetall("tablero:config")
    if not cfg:
        return {"n": 0}
    n, seg, inicio = int(cfg["n"]), float(cfg["segundos"]), float(cfg["inicio"])
    ahora = time.time()
    pipe = r.pipeline()
    for i in range(n):
        pipe.hgetall(f"tablero:casilla:{i}")
    casillas, workers, fin = [], [], inicio
    for c in pipe.execute():
        e = c.get("estado", "cola")
        if e == "proceso" and ahora - float(c["inicio"]) > seg + 4:
            e = "perdida"
        if c.get("worker") and c["worker"] not in workers and e != "cola":
            workers.append(c["worker"])
        if e == "hecha":
            fin = max(fin, float(c["fin"]))
        casillas.append({"estado": e, "worker": c.get("worker"), "ej": int(c.get("ejecuciones", 0))})
    hechas = sum(c["estado"] == "hecha" for c in casillas)
    activo = any(c["estado"] in ("cola", "proceso") for c in casillas)
    return {
        "n": n, "hechas": hechas, "modo": cfg.get("modo"),
        "perdidas": sum(c["estado"] == "perdida" for c in casillas),
        "repetidas": sum(c["ej"] > 1 for c in casillas),
        "en_cola": broker.llen("celery"),
        "segundos": round((ahora if activo else fin) - inicio, 1),
        "workers": sorted(workers), "casillas": casillas,
        "informe": r.hgetall("tablero:informe"),
    }


class H(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith("/estado"):
            body, tipo = json.dumps(estado()).encode(), "application/json"
        else:
            body, tipo = HTML.encode(), "text/html; charset=utf-8"
        self.send_response(200)
        self.send_header("content-type", tipo)
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    print("Tablero en :8090", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8090), H).serve_forever()
