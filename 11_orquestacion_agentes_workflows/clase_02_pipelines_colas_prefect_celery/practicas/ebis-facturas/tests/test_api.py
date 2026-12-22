import pytest
from fastapi.testclient import TestClient

CLAVE = {"X-API-Key": "ebis-demo-2026"}
FACTURA = {
    "numero": "F-2026-0147",
    "proveedor": "Suministros Levante SL",
    "cif": "B12345678",
    "fecha": "26/11/2026",
    "base": 420.0,
    "iva": 88.2,
    "total": 508.2,
}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("EBIS_DB", str(tmp_path / "test.db"))
    from ebis_facturas_api.main import app

    with TestClient(app) as c:
        yield c


def test_health_sin_clave(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_sin_api_key_401(client):
    assert client.post("/facturas", json=FACTURA).status_code == 401


def test_validar_ok(client):
    r = client.post("/facturas/validar", json=FACTURA, headers=CLAVE).json()
    assert r == {"valida": True, "estado_sugerido": "OK", "errores": [], "avisos": []}


def test_validar_importe_alto_revisar(client):
    f = {**FACTURA, "base": 1000, "iva": 210, "total": 1210}
    assert client.post("/facturas/validar", json=f, headers=CLAVE).json()["estado_sugerido"] == "revisar"


def test_validar_rechazar(client):
    f = {**FACTURA, "cif": "", "total": 500}
    r = client.post("/facturas/validar", json=f, headers=CLAVE).json()
    assert r["estado_sugerido"] == "rechazar"
    assert len(r["errores"]) == 2  # falta CIF + base+IVA no cuadra


def test_json_mal_formado_422(client):
    r = client.post("/facturas", json={**FACTURA, "estado": "OK", "total": "mucho"}, headers=CLAVE)
    assert r.status_code == 422
    assert r.json()["detail"][0]["loc"] == ["body", "total"]


def test_registrar_y_consultar(client):
    r = client.post("/facturas", json={**FACTURA, "estado": "OK"}, headers=CLAVE)
    assert r.status_code == 201
    body = r.json()
    assert body["fecha"] == "2026-11-26" and body["total"] == 508.2
    # Reenviar la misma factura no la duplica
    r2 = client.post("/facturas", json={**FACTURA, "estado": "revisar"}, headers=CLAVE)
    assert r2.status_code == 200 and r2.json()["estado"] == "revisar"
    assert len(client.get("/facturas", headers=CLAVE).json()) == 1
    assert client.get("/facturas/F-2026-0147", headers=CLAVE).json()["estado"] == "revisar"
    assert client.get("/facturas/NOEXISTE", headers=CLAVE).status_code == 404
    res = client.get("/facturas/resumen", headers=CLAVE).json()
    assert res["num_facturas"] == 1 and res["por_estado"] == {"revisar": 1}


def test_proveedores(client):
    assert client.get("/proveedores/b12345678", headers=CLAVE).json()["homologado"] is True
    assert client.get("/proveedores/X0000000X", headers=CLAVE).status_code == 404
