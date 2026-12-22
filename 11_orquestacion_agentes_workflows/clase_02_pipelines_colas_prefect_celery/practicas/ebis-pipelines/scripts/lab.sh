#!/usr/bin/env bash
# Ejecuta un comando dentro del contenedor lab:  ./scripts/lab.sh python flows/e1_ventas.py --paralelo
cd "$(dirname "$0")/.." && docker compose exec lab "$@"
