from datetime import date, datetime
from decimal import Decimal

from ebis_facturas_api.agregados import totales_por_proveedor
from ebis_facturas_api.models import Estado, Factura


def factura(numero, cif, total, proveedor="Proveedor"):
    total = Decimal(str(total))
    return Factura(numero=numero, proveedor=proveedor, cif=cif, fecha=date(2026, 11, 26),
                   base=total, iva=Decimal("0"), total=total, estado=Estado.OK, creado=datetime(2026, 11, 26))


def test_lista_vacia():
    assert totales_por_proveedor([]) == []


def test_un_proveedor_con_dos_facturas():
    r = totales_por_proveedor([factura("F1", "B12345678", 100, "Levante"), factura("F2", "B12345678", 50.5, "Otro")])
    assert r == [{"cif": "B12345678", "proveedor": "Levante", "num_facturas": 2, "importe_total": Decimal("150.50")}]


def test_orden_por_importe_descendente():
    r = totales_por_proveedor([factura("F1", "B11111111", 10), factura("F2", "B22222222", 300),
                               factura("F3", "B11111111", 20)])
    assert [g["cif"] for g in r] == ["B22222222", "B11111111"]
    assert r[1]["importe_total"] == Decimal("30")


def test_empate_ordena_por_cif():
    r = totales_por_proveedor([factura("F1", "B22222222", 100), factura("F2", "B11111111", 100)])
    assert [g["cif"] for g in r] == ["B11111111", "B22222222"]
