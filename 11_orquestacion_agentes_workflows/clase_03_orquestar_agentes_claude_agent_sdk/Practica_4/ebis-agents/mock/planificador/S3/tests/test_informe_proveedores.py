import pytest
from fastapi.testclient import TestClient

CLAVE = {"X-API-Key": "ebis-demo-2026"}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("EBIS_DB", str(tmp_path / "test.db"))
    from ebis_facturas_api.main import app

    with TestClient(app) as c:
        yield c


def registrar(client, numero, cif, total, estado="OK", proveedor="Proveedor de la factura"):
    f = {"numero": numero, "proveedor": proveedor, "cif": cif, "fecha": "26/11/2026",
         "base": total, "iva": 0, "total": total, "estado": estado}
    assert client.post("/facturas", json=f, headers=CLAVE).status_code == 201


def test_sin_clave_401(client):
    assert client.get("/informes/proveedores").status_code == 401


def test_sin_facturas_lista_vacia(client):
    assert client.get("/informes/proveedores", headers=CLAVE).json() == []


def test_dos_proveedores_ordenados_por_importe(client):
    registrar(client, "F1", "B12345678", 100)
    registrar(client, "F2", "B87654321", 500)
    registrar(client, "F3", "B12345678", 50)
    r = client.get("/informes/proveedores", headers=CLAVE).json()
    assert [(g["cif"], g["num_facturas"], g["importe_total"]) for g in r] == [("B87654321", 1, 500.0),
                                                                              ("B12345678", 2, 150.0)]
    assert r[0]["proveedor"] == "Papelería Central SL" and r[0]["homologado"] is True


def test_proveedor_fuera_del_maestro(client):
    registrar(client, "F1", "B11111111", 80, proveedor="Talleres Sur SL")
    g = client.get("/informes/proveedores", headers=CLAVE).json()[0]
    assert g["proveedor"] == "Talleres Sur SL" and g["homologado"] is None


def test_filtro_por_estado(client):
    registrar(client, "F1", "B12345678", 100, estado="OK")
    registrar(client, "F2", "B99887766", 2000, estado="revisar")
    r = client.get("/informes/proveedores", params={"estado": "revisar"}, headers=CLAVE).json()
    assert [g["cif"] for g in r] == ["B99887766"] and r[0]["homologado"] is False
