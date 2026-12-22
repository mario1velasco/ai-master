"""ERP simulado de EBIS: la API que el workflow de n8n llama para validar y registrar facturas."""

import os
from collections import Counter
from contextlib import asynccontextmanager
from datetime import date
from decimal import Decimal
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query, Response, Security, status
from fastapi.security import APIKeyHeader

from . import db
from .agregados import totales_por_proveedor
from .models import Estado, Factura, FacturaBase, FacturaIn, Proveedor, Resumen, TotalProveedor, Validacion
from .reglas import validar

API_KEY = os.environ.get("EBIS_API_KEY", "ebis-demo-2026")
_cabecera = APIKeyHeader(name="X-API-Key", auto_error=False)


def comprobar_api_key(clave: Annotated[str | None, Security(_cabecera)]) -> None:
    if clave != API_KEY:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Falta la cabecera X-API-Key o no es válida")


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.inicializar()
    yield


app = FastAPI(
    title="EBIS Facturas API",
    version="1.0.0",
    description="ERP simulado para el workflow **EBIS Facturas** de n8n. "
    "Todas las rutas salvo `/health` exigen la cabecera `X-API-Key`.",
    lifespan=lifespan,
)
protegido = [Depends(comprobar_api_key)]


@app.get("/health", tags=["sistema"])
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/facturas/validar", tags=["facturas"], dependencies=protegido)
def validar_factura(factura: FacturaBase) -> Validacion:
    """Aplica las reglas de negocio y sugiere un estado (OK, revisar o rechazar). No guarda nada."""
    return validar(factura)


@app.post("/facturas", tags=["facturas"], dependencies=protegido, status_code=201)
def registrar_factura(factura: FacturaIn, response: Response) -> Factura:
    """Registra la factura. Si el número ya existe la actualiza (200) en lugar de duplicarla."""
    guardada, nueva = db.guardar(factura)
    if not nueva:
        response.status_code = status.HTTP_200_OK
    return guardada


@app.get("/facturas", tags=["facturas"], dependencies=protegido)
def listar_facturas(
    estado: Estado | None = None,
    fecha: Annotated[date | None, Query(description="Día de registro (aaaa-mm-dd)")] = None,
) -> list[Factura]:
    return db.listar(estado.value if estado else None, fecha)


@app.get("/facturas/resumen", tags=["facturas"], dependencies=protegido)
def resumen(fecha: date | None = None) -> Resumen:
    """Totales por estado. Útil para el informe diario (Schedule Trigger)."""
    facturas = db.listar(None, fecha)
    return Resumen(
        fecha=fecha,
        num_facturas=len(facturas),
        por_estado=dict(Counter(f.estado.value for f in facturas)),
        importe_total=sum((f.total for f in facturas), Decimal("0")),
    )


@app.get("/facturas/{numero}", tags=["facturas"], dependencies=protegido)
def obtener_factura(numero: str) -> Factura:
    factura = db.obtener(numero)
    if factura is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"No existe la factura {numero}")
    return factura


@app.delete("/facturas", tags=["sistema"], dependencies=protegido)
def vaciar_facturas() -> dict[str, int]:
    """Borra todas las facturas. Pensado para reiniciar la demo antes de clase."""
    return {"borradas": db.borrar_todo()}


@app.get("/informes/proveedores", tags=["informes"], dependencies=protegido)
def informe_proveedores(estado: Estado | None = None) -> list[TotalProveedor]:
    """Número de facturas e importe total por proveedor, de mayor a menor importe."""
    maestro = db.proveedores()
    filas = []
    for g in totales_por_proveedor(db.listar(estado.value if estado else None)):
        p = maestro.get(g["cif"])
        filas.append(TotalProveedor(**{**g, "proveedor": p.nombre if p else g["proveedor"],
                                       "homologado": p.homologado if p else None}))
    return filas


@app.get("/proveedores/{cif}", tags=["proveedores"], dependencies=protegido)
def obtener_proveedor(cif: str) -> Proveedor:
    """Consulta el maestro de proveedores. 404 si el CIF no está dado de alta."""
    p = db.proveedor(cif)
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Proveedor {cif} no dado de alta")
    return p


def run() -> None:
    """Punto de entrada de `uv run ebis-facturas-api`."""
    import uvicorn

    uvicorn.run(
        "ebis_facturas_api.main:app",
        host=os.environ.get("HOST", "0.0.0.0"),
        port=int(os.environ.get("PORT", "8000")),
    )
