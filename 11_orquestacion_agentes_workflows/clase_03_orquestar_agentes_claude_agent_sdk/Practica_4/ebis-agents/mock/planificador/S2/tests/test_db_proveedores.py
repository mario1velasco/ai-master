import pytest

from ebis_facturas_api import db


@pytest.fixture(autouse=True)
def base_temporal(tmp_path, monkeypatch):
    monkeypatch.setenv("EBIS_DB", str(tmp_path / "test.db"))
    db.inicializar()


def test_maestro_completo_indexado_por_cif():
    maestro = db.proveedores()
    assert set(maestro) == {"B12345678", "B87654321", "A11223344", "B99887766"}
    assert maestro["B12345678"].nombre == "Suministros Levante SL"


def test_homologado_es_bool():
    maestro = db.proveedores()
    assert maestro["B99887766"].homologado is False
    assert all(isinstance(p.homologado, bool) for p in maestro.values())


def test_coincide_con_proveedor():
    assert db.proveedores()["A11223344"] == db.proveedor("a11223344")
