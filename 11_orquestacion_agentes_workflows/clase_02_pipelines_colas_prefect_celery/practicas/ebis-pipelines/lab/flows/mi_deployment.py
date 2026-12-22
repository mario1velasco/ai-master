"""Ejercicio 2 · Parte 5 · Registrar el flow como deployment (punto de partida).

Si te atascas, la solución está en lab/solucion/mi_deployment.py.

    python flows/mi_deployment.py      # se queda a la escucha (Ctrl+C para parar)
"""
from prefect.schedules import Cron

from mi_lote import mi_lote

if __name__ == "__main__":
    # Registra el deployment «nocturno» y se queda a la escucha ejecutando sus runs
    mi_lote.serve(
        name="nocturno",
        schedules=[Cron("0 2 * * *", timezone="Europe/Madrid")],   # cada noche a las 02:00
        parameters={"n": 5, "reintentos": 3},
    )
