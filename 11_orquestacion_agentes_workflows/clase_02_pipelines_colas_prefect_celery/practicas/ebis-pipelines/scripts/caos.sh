#!/usr/bin/env bash
# Fallos inyectados antes de llamar a OpenAI (no gastan tokens):  ./scripts/caos.sh on [0.3]   |   ./scripts/caos.sh off
cd "$(dirname "$0")/.."
if [ "$1" = "on" ]; then
  docker compose exec redis redis-cli -n 3 HSET llm:config error_rate "${2:-0.3}" seed 150 >/dev/null
  docker compose exec redis redis-cli -n 3 SET llm:sorteos 0 >/dev/null
  echo "Fallos inyectados: ${2:-0.3} de las peticiones devuelven 503"
else
  docker compose exec redis redis-cli -n 3 HSET llm:config error_rate 0 >/dev/null
  echo "Fallos inyectados: desactivados"
fi
