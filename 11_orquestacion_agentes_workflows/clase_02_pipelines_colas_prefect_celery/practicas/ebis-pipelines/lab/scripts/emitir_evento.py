"""Emite el evento ebis.lote.recibido (lo escucha el deployment del paso a paso del evento)."""
from datetime import date

from prefect.events import emit_event

ev = emit_event(
    event="ebis.lote.recibido",
    resource={"prefect.resource.id": f"ebis.lote.{date.today()}"},
    payload={"facturas": 10, "origen": "buzón de proveedores"},
)
print(f"Evento emitido: {ev.event} · {ev.resource.id}" if ev else "No se pudo emitir el evento")
