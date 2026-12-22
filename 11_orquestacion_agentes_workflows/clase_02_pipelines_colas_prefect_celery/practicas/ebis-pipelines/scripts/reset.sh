#!/usr/bin/env bash
# Deja la demo como al principio (sin borrar el historial de Prefect).
#   ./scripts/reset.sh          contadores del LLM, fallos inyectados, caché de Prefect, cola, tablero y facturas
#   ./scripts/reset.sh todo     además borra volúmenes (historial de Prefect) y vuelve a arrancar
cd "$(dirname "$0")/.."
if [ "$1" = "todo" ]; then docker compose down -v && docker compose up -d && exit; fi
curl -s -X DELETE localhost:8000/facturas -H 'X-API-Key: ebis-demo-2026' >/dev/null
docker compose exec lab sh -c 'rm -rf /root/.prefect/storage/*'
docker compose exec redis redis-cli FLUSHALL >/dev/null
echo "Reset hecho: LLM, caché, cola, tablero y facturas a cero"
