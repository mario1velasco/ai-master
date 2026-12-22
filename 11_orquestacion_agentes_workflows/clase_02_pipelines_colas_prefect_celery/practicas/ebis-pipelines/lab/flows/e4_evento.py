"""Paso a paso · Un pipeline que reacciona a un evento.

Sirve el flow del lote como deployment con DOS disparadores:
  - un horario (todas las noches a las 2:00, hora de Madrid)
  - un evento propio: ebis.lote.recibido

    python flows/e4_evento.py            # se queda a la escucha (Ctrl+C para parar)
    python scripts/emitir_evento.py      # desde otra terminal: emite el evento
"""
from prefect.events import DeploymentEventTrigger
from prefect.schedules import Cron

from lote_facturas import lote_facturas

if __name__ == "__main__":
    lote_facturas.serve(
        name="nocturno",
        schedules=[Cron("0 2 * * *", timezone="Europe/Madrid")],
        triggers=[DeploymentEventTrigger(expect={"ebis.lote.recibido"})],
        parameters={"n": 10, "reintentos": 3},
    )
