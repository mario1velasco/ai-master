# EBIS Facturas API

API REST que simula el sistema de gestión de facturas de una empresa (un ERP).
Hecha con FastAPI y Pydantic; guarda los datos en SQLite.

## Construir la imagen Docker

```bash
docker build -t ebis-facturas-api .
```

El entorno de `../ebis-n8n` usa esta imagen. Repite el `docker build` solo si cambias el código.

## Uso

- Documentación interactiva: http://localhost:8000/docs
- Todas las rutas salvo `/health` exigen la cabecera `X-API-Key: ebis-demo-2026`.

| Método | Ruta | Qué hace |
|---|---|---|
| GET | `/health` | Comprobación de vida |
| POST | `/facturas` | Registra una factura (si el número ya existe, la actualiza) |
| GET | `/facturas` | Lista las facturas (filtros opcionales `estado` y `fecha`) |
| GET | `/facturas/{numero}` | Una factura |
| GET | `/facturas/resumen` | Totales por estado |
| POST | `/facturas/validar` | Valida una factura sin guardarla |
| GET | `/proveedores/{cif}` | Maestro de proveedores (404 si el CIF no está dado de alta) |
| DELETE | `/facturas` | Borra todas las facturas |

Si el cuerpo no cumple el modelo de datos, la API responde 422 e indica qué campo falla.
