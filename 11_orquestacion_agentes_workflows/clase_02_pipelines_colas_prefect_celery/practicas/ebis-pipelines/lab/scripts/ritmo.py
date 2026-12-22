"""Cambia en caliente el rate_limit de una tarea en todos los workers (paso a paso de rate_limit).

    python scripts/ritmo.py 4/s          # tareas.extraer a 4 por segundo
    python scripts/ritmo.py 0            # sin límite
"""
import sys

sys.path.insert(0, "/lab")
sys.path.insert(0, "/lab/cola")
from tareas import app  # noqa: E402

limite = sys.argv[1] if len(sys.argv) > 1 else "4/s"
respuesta = app.control.rate_limit("tareas.extraer", None if limite == "0" else limite, reply=True)
for r in respuesta:
    for worker, res in r.items():
        print(f"{worker}: {res.get('ok') or res}")
