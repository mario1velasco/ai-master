"""Reglas de negocio. Viven en código (testeables), n8n solo las invoca."""

import re
from decimal import Decimal

from .models import Estado, FacturaBase, Validacion

UMBRAL_REVISION = Decimal("1000")
TIPOS_IVA = (Decimal("0.21"), Decimal("0.10"), Decimal("0.04"), Decimal("0"))
_CIF = re.compile(r"^[ABCDEFGHJNPQRSUVW]\d{7}[0-9A-J]$")
_NIF = re.compile(r"^\d{8}[A-Z]$")


def formato_cif_valido(cif: str) -> bool:
    return bool(_CIF.match(cif) or _NIF.match(cif))


def validar(f: FacturaBase) -> Validacion:
    errores: list[str] = []
    avisos: list[str] = []

    if f.total <= 0:
        errores.append("El total debe ser mayor que 0")
    if not f.cif:
        errores.append("Falta el CIF del proveedor")
    elif not formato_cif_valido(f.cif):
        errores.append(f"CIF con formato no válido: {f.cif}")
    if abs(f.base + f.iva - f.total) > Decimal("0.01"):
        errores.append(f"Base + IVA ({f.base + f.iva}) no coincide con el total ({f.total})")
    if f.base > 0 and not any(abs(f.base * t - f.iva) <= Decimal("0.02") for t in TIPOS_IVA):
        avisos.append("La cuota de IVA no corresponde a un tipo habitual (21 %, 10 %, 4 %)")

    if errores:
        estado = Estado.RECHAZAR
    elif f.total >= UMBRAL_REVISION:
        estado = Estado.REVISAR
    else:
        estado = Estado.OK
    return Validacion(valida=not errores, estado_sugerido=estado, errores=errores, avisos=avisos)
