"""Envía un lote de tareas a la cola de Celery.

    python scripts/lanzar.py 60                    # 60 casillas de 1 s (Ejemplos 3 y 4)
    python scripts/lanzar.py 60 --segundos 3       # tareas más largas
    python scripts/lanzar.py 60 --chord            # al terminar todas, la tarea informe
    python scripts/lanzar.py 60 --veneno 30        # plan B del Ejemplo 4
    python scripts/lanzar.py 200 --tarea extraer   # 200 llamadas al LLM (paso a paso de rate_limit)
"""
import argparse
import sys
import time

sys.path.insert(0, "/lab")
sys.path.insert(0, "/lab/cola")
from celery import chord, group  # noqa: E402

from comun import generar_lote  # noqa: E402
from tareas import extraer, informe, procesar, r  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument("n", type=int, nargs="?", default=60)
p.add_argument("--segundos", type=float, default=1.0)
p.add_argument("--tarea", choices=["procesar", "extraer"], default="procesar")
p.add_argument("--chord", action="store_true")
p.add_argument("--veneno", type=int)
a = p.parse_args()

if a.tarea == "extraer":
    for texto in generar_lote(a.n):
        extraer.delay(texto)
    print(f"{a.n} tareas 'extraer' en la cola")
    sys.exit()

for k in r.scan_iter("tablero:*"):
    r.delete(k)
r.hset("tablero:config", mapping={"n": a.n, "segundos": a.segundos, "inicio": time.time(),
                                  "modo": "chord" if a.chord else "lote"})
firmas = [procesar.s(i, a.segundos, a.veneno) for i in range(a.n)]
if a.chord:
    chord(firmas)(informe.s())          # fan-out + fan-in: informe recibe los n resultados
else:
    group(firmas).apply_async()
print(f"{a.n} tareas en la cola · tablero en http://localhost:8090")
