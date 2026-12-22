"""Ejercicio 2 · Parte 5 · Registrar el flow como deployment (SOLUCIÓN).

    python solucion/mi_deployment.py      # se queda a la escucha (Ctrl+C para parar)
"""
from prefect.schedules import Cron

from mi_lote import mi_lote

if __name__ == "__main__":
    mi_lote.serve(
        name="nocturno",
        schedules=[Cron("0 2 * * *", timezone="Europe/Madrid")],
        parameters={"n": 5, "reintentos": 3},
    )
