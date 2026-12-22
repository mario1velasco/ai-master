#!/usr/bin/env bash
# Límite simulado del proveedor (peticiones por segundo; el resto recibe 429 sin llamar a OpenAI):
#   ./scripts/limite.sh 5   |   ./scripts/limite.sh 0 (sin límite)
cd "$(dirname "$0")/.."
docker compose exec redis redis-cli -n 3 HSET llm:config rps_limit "${1:-5}" >/dev/null
echo "Límite simulado: ${1:-5} peticiones por segundo (0 = sin límite)"
