"""Modelos Pydantic: el contrato de datos entre n8n y la API."""

from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer, field_validator


# En JSON enviamos los importes como número (no como texto) para que n8n opere con ellos.
Importe = Annotated[
    Decimal,
    Field(max_digits=12, decimal_places=2),
    PlainSerializer(float, return_type=float, when_used="json"),
]


class Estado(StrEnum):
    OK = "OK"
    REVISAR = "revisar"
    RECHAZAR = "rechazar"


class FacturaBase(BaseModel):
    """Campos que extrae el nodo de IA del texto de la factura."""

    model_config = ConfigDict(str_strip_whitespace=True)

    numero: str = Field(min_length=1, max_length=40, examples=["F-2026-0147"])
    proveedor: str = Field(min_length=1, max_length=200, examples=["Suministros Levante SL"])
    cif: str = Field(default="", max_length=12, examples=["B12345678"])
    fecha: date = Field(examples=["2026-11-26"])
    base: Importe = Field(examples=[420.00])
    iva: Importe = Field(examples=[88.20])
    total: Importe = Field(examples=[508.20])

    @field_validator("fecha", mode="before")
    @classmethod
    def acepta_fecha_espanola(cls, v):
        """El LLM devuelve 'dd/mm/aaaa'; también aceptamos ISO 'aaaa-mm-dd'."""
        if isinstance(v, str) and "/" in v:
            try:
                return datetime.strptime(v.strip(), "%d/%m/%Y").date()
            except ValueError as e:
                raise ValueError("fecha debe ser dd/mm/aaaa o aaaa-mm-dd") from e
        return v

    @field_validator("cif")
    @classmethod
    def cif_en_mayusculas(cls, v: str) -> str:
        return v.replace("-", "").replace(" ", "").upper()


class FacturaIn(FacturaBase):
    """Lo que n8n envía al guardar: la factura más el estado decidido en el workflow."""

    estado: Estado


class Factura(FacturaIn):
    """Lo que devuelve la API."""

    creado: datetime


class Validacion(BaseModel):
    valida: bool
    estado_sugerido: Estado
    errores: list[str]
    avisos: list[str]


class Proveedor(BaseModel):
    cif: str
    nombre: str
    email: str
    homologado: bool


class Resumen(BaseModel):
    fecha: date | None
    num_facturas: int
    por_estado: dict[str, int]
    importe_total: Importe


class TotalProveedor(BaseModel):
    """Una fila del informe por proveedor."""

    cif: str
    proveedor: str
    num_facturas: int
    importe_total: Importe
    homologado: bool | None
