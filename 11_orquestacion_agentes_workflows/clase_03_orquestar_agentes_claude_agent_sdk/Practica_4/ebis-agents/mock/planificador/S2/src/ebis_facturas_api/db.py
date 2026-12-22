"""Persistencia en SQLite (biblioteca estándar). Sin servidor de base de datos."""

import os
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date

from .models import Factura, FacturaIn, Proveedor

DB_PATH = os.environ.get("EBIS_DB", "ebis_facturas.db")

ESQUEMA = """
CREATE TABLE IF NOT EXISTS facturas (
  numero TEXT PRIMARY KEY, proveedor TEXT NOT NULL, cif TEXT, fecha TEXT NOT NULL,
  base TEXT NOT NULL, iva TEXT NOT NULL, total TEXT NOT NULL, estado TEXT NOT NULL,
  creado TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS proveedores (
  cif TEXT PRIMARY KEY, nombre TEXT NOT NULL, email TEXT NOT NULL, homologado INTEGER NOT NULL
);
"""

PROVEEDORES_INICIALES = [
    ("B12345678", "Suministros Levante SL", "facturacion@levante.example", 1),
    ("B87654321", "Papelería Central SL", "admin@papeleriacentral.example", 1),
    ("A11223344", "Servicios Cloud Iberia SA", "billing@cloudiberia.example", 1),
    ("B99887766", "Consultoría Norte SL", "cobros@consultorianorte.example", 0),
]


@contextmanager
def conexion() -> Iterator[sqlite3.Connection]:
    con = sqlite3.connect(os.environ.get("EBIS_DB", DB_PATH))
    con.row_factory = sqlite3.Row
    try:
        yield con
        con.commit()
    finally:
        con.close()


def inicializar() -> None:
    with conexion() as con:
        con.executescript(ESQUEMA)
        con.executemany("INSERT OR IGNORE INTO proveedores VALUES (?,?,?,?)", PROVEEDORES_INICIALES)


def _a_factura(r: sqlite3.Row) -> Factura:
    return Factura.model_validate(dict(r))


def guardar(f: FacturaIn) -> tuple[Factura, bool]:
    """Inserta o actualiza (idempotente: reenviar la misma factura no la duplica)."""
    with conexion() as con:
        existia = con.execute("SELECT 1 FROM facturas WHERE numero=?", (f.numero,)).fetchone()
        con.execute(
            """INSERT INTO facturas (numero, proveedor, cif, fecha, base, iva, total, estado)
               VALUES (?,?,?,?,?,?,?,?)
               ON CONFLICT(numero) DO UPDATE SET proveedor=excluded.proveedor, cif=excluded.cif,
                 fecha=excluded.fecha, base=excluded.base, iva=excluded.iva,
                 total=excluded.total, estado=excluded.estado""",
            (f.numero, f.proveedor, f.cif, f.fecha.isoformat(), str(f.base), str(f.iva),
             str(f.total), f.estado.value),
        )
        r = con.execute("SELECT * FROM facturas WHERE numero=?", (f.numero,)).fetchone()
    return _a_factura(r), not existia


def obtener(numero: str) -> Factura | None:
    with conexion() as con:
        r = con.execute("SELECT * FROM facturas WHERE numero=?", (numero,)).fetchone()
    return _a_factura(r) if r else None


def listar(estado: str | None = None, fecha: date | None = None) -> list[Factura]:
    sql, args = "SELECT * FROM facturas WHERE 1=1", []
    if estado:
        sql += " AND estado=?"
        args.append(estado)
    if fecha:
        sql += " AND date(creado)=?"
        args.append(fecha.isoformat())
    with conexion() as con:
        filas = con.execute(sql + " ORDER BY creado DESC", args).fetchall()
    return [_a_factura(r) for r in filas]


def borrar_todo() -> int:
    with conexion() as con:
        return con.execute("DELETE FROM facturas").rowcount


def proveedor(cif: str) -> Proveedor | None:
    with conexion() as con:
        r = con.execute("SELECT * FROM proveedores WHERE cif=?", (cif.upper(),)).fetchone()
    return Proveedor(**{**dict(r), "homologado": bool(r["homologado"])}) if r else None


def proveedores() -> dict[str, Proveedor]:
    """El maestro completo, indexado por CIF."""
    with conexion() as con:
        filas = con.execute("SELECT * FROM proveedores ORDER BY cif").fetchall()
    return {r["cif"]: Proveedor(**{**dict(r), "homologado": bool(r["homologado"])}) for r in filas}
