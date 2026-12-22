#!/usr/bin/env bash
# Arranca N workers de Celery:  ./scripts/workers.sh 5            (5 workers, 1 proceso cada uno)
#                               ./scripts/workers.sh 5 1 late     (con acks_late)
#                               ./scripts/workers.sh 1 16         (1 worker con 16 procesos)
cd "$(dirname "$0")/.."
N=${1:-1}; C=${2:-1}; ACK=0; [ "$3" = "late" ] && ACK=1
WORKER_C=$C ACKS_LATE=$ACK docker compose up -d --scale worker="$N" --force-recreate --no-deps worker
docker compose ps worker --format '{{.Name}}  {{.Status}}'
