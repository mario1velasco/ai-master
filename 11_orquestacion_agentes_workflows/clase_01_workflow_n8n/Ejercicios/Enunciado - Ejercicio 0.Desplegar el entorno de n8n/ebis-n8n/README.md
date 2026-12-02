# Entorno n8n + Mailpit + Postgres + EBIS Facturas API

```bash
# 1) Construir la imagen de la API (una vez)
cd ../ebis-facturas && docker build -t ebis-facturas-api .
# 2) Levantar el entorno
cd ../ebis-n8n && docker compose up -d
```

| Servicio | Desde el navegador | Desde n8n |
|---|---|---|
| n8n | http://localhost:5678 | — |
| Mailpit (correo de pruebas) | http://localhost:8025 | host `mailpit`, puerto `1025` |
| EBIS Facturas API | http://localhost:8000/docs | `http://api:8000` (cabecera `X-API-Key: ebis-demo-2026`) |
| Postgres | localhost:5432 | host `postgres`, BD/usuario/contraseña `ebis` |

Scripts:

- `./scripts/factura.sh ok|revisar|rechazar|no-homologado [test] [ruta]`: envía una factura de prueba a un webhook de n8n.
- `./scripts/reset.sh`: vacía Postgres, Mailpit y las facturas de la API.

Parar: `docker compose stop` · Borrar todo, incluidos los datos: `docker compose down -v`
