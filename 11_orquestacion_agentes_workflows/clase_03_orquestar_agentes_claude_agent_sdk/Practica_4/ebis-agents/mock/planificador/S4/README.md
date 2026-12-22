# ebis-facturas · API de ejemplo (uv + FastAPI + Pydantic)

ERP simulado para el workflow EBIS Facturas. Guarda en SQLite.

```bash
uv sync
uv run ebis-facturas-api        # http://localhost:8000/docs
uv run pytest                   # tests
```

En clase no hace falta arrancarla a mano: `ebis-n8n/docker-compose.yml` la construye y la levanta. Desde n8n se llama como `http://api:8000`.

Todas las rutas salvo `/health` exigen la cabecera `X-API-Key: ebis-demo-2026` (variable `EBIS_API_KEY`).

| Método | Ruta | Qué hace |
|---|---|---|
| GET | `/health` | Comprobación de vida |
| POST | `/facturas/validar` | Reglas de negocio y estado sugerido (no guarda) |
| POST | `/facturas` | Registra la factura (201) o la actualiza si ya existe (200) |
| GET | `/facturas` · `/facturas/{numero}` · `/facturas/resumen` | Consultas |
| GET | `/proveedores/{cif}` | Maestro de proveedores (404 si no existe) |
| GET | `/informes/proveedores` | Totales por proveedor (filtro opcional `estado`) |
| DELETE | `/facturas` | Vacía las facturas (reiniciar la demo) |

Un JSON que no cumple el modelo devuelve **422** indicando el campo.

## Informe por proveedor

```bash
curl -H "X-API-Key: ebis-demo-2026" "http://localhost:8000/informes/proveedores?estado=OK"
```

```json
[
  {"cif": "B12345678", "proveedor": "Suministros Levante SL", "num_facturas": 2, "importe_total": 1016.4, "homologado": true},
  {"cif": "B11111111", "proveedor": "Talleres Sur SL", "num_facturas": 1, "importe_total": 121.0, "homologado": null}
]
```

Ordenado por importe total, de mayor a menor. `homologado` es `null` si el CIF no está en el maestro de proveedores.
