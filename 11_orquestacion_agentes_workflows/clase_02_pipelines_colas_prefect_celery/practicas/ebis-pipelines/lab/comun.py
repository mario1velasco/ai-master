"""Configuración y datos compartidos por los flows y las tareas de la sesión."""
import os
import random

API_URL = os.environ.get("API_URL", "http://api:8000")
API_KEY = os.environ.get("EBIS_API_KEY", "ebis-demo-2026")
REDIS_URL = os.environ.get("REDIS_URL", "redis://redis:6379")
CABECERAS_API = {"X-API-Key": API_KEY}

PROVEEDORES = [
    ("Suministros Levante SL", "B12345678"),
    ("Papelería Central SL", "B87654321"),
    ("Servicios Cloud Iberia SA", "A11223344"),
    ("Consultoría Norte SL", "B55667788"),
    ("Transportes del Ebro SL", "B99887766"),
    ("Limpiezas Atlántico SL", "B44556677"),
]


def _eur(x: float) -> str:
    """1234.5 -> '1.234,50' (formato español, como en las facturas en papel)."""
    return f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def generar_lote(n: int = 40, cambiar: int = 0) -> list[str]:
    """Lote determinista de n facturas en texto libre.

    Cada 9.ª factura no trae CIF y cada 13.ª tiene un total que no cuadra (se rechazan);
    las de más de 1.000 € quedan para revisar. `cambiar=k` modifica las k primeras.
    """
    rng = random.Random(2026)
    textos = []
    for i in range(1, n + 1):
        nombre, cif = PROVEEDORES[i % len(PROVEEDORES)]
        base = round(rng.choice([80, 120, 250, 420, 640, 900, 1500, 2000]) * rng.uniform(0.8, 1.2), 2)
        if i <= cambiar:
            base = round(base + 10, 2)
        tipo = rng.choice([0.21, 0.21, 0.21, 0.10, 0.04])
        iva = round(base * tipo, 2)
        total = round(base + iva, 2)
        if i % 9 == 0:
            cif = ""
        if i % 13 == 0:
            total = round(total + 50, 2)
        dia = 1 + (i % 28)
        textos.append(
            f"FACTURA F-2026-{1000 + i:04d} · {nombre} · CIF {cif} · Fecha {dia:02d}/11/2026 · "
            f"Base {_eur(base)} € · IVA {_eur(iva)} € · Total {_eur(total)} €"
        )
    return textos
