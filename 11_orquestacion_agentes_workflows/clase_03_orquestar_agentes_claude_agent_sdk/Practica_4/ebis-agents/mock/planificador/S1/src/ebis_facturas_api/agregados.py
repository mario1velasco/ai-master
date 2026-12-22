"""Agregados sobre listas de facturas. Funciones puras: no tocan la base de datos."""

from decimal import Decimal

from .models import Factura


def totales_por_proveedor(facturas: list[Factura]) -> list[dict]:
    """Número de facturas e importe total por CIF, de mayor a menor importe (a igualdad, por CIF)."""
    grupos: dict[str, dict] = {}
    for f in facturas:
        g = grupos.setdefault(f.cif, {"cif": f.cif, "proveedor": f.proveedor, "num_facturas": 0,
                                      "importe_total": Decimal("0")})
        g["num_facturas"] += 1
        g["importe_total"] += f.total
    return sorted(grupos.values(), key=lambda g: (-g["importe_total"], g["cif"]))
