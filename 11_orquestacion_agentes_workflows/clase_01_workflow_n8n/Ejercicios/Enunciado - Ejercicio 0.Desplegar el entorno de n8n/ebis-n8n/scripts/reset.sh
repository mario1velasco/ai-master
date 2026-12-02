#!/usr/bin/env bash
# Vacía la tabla facturas, el buzón de Mailpit y las facturas de la API.
set -euo pipefail
cd "$(dirname "$0")/.."
docker compose exec -T postgres psql -U ebis -d ebis -c "TRUNCATE facturas;"
curl -sS -X DELETE http://localhost:8025/api/v1/messages -o /dev/null && echo "Mailpit vacío"
curl -sS -X DELETE http://localhost:8000/facturas -H "X-API-Key: ebis-demo-2026"; echo
