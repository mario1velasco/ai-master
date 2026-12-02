#!/usr/bin/env bash
# Envía una factura de prueba al webhook de n8n.
#   ./scripts/factura.sh ok|revisar|rechazar|no-homologado [test] [path]
#   test  → usa /webhook-test/ (mientras construyes, tras pulsar "Listen for test event")
#   path  → ruta del webhook (por defecto: facturas)
set -euo pipefail
tipo=${1:-ok}; modo=${2:-}; path=${3:-facturas}
[[ "$modo" == "test" ]] && base=webhook-test || base=webhook
case "$tipo" in
  ok)       t="FACTURA F-001 · Suministros Levante SL · CIF B12345678 · Fecha 26/11/2026 · Base 400,00 € · IVA 84,00 € · Total 484,00 €" ;;
  revisar)  t="FACTURA F-002 · Servicios Cloud Iberia SA · CIF A11223344 · Fecha 27/11/2026 · Base 4.132,23 € · IVA 867,77 € · Total 5.000,00 €" ;;
  rechazar) t="FACTURA F-003 · Consultoría Norte SL · CIF  · Fecha 27/11/2026 · Base 100,00 € · IVA 21,00 € · Total 121,00 €" ;;
  no-homologado) t="FACTURA F-004 · Consultoría Norte SL · CIF B99887766 · Fecha 28/11/2026 · Base 200,00 € · IVA 42,00 € · Total 242,00 €" ;;
  *) echo "uso: $0 ok|revisar|rechazar|no-homologado [test] [path]"; exit 1 ;;
esac
curl -sS -X POST "http://localhost:5678/$base/$path" -H "Content-Type: application/json" \
  -d "{\"texto\": \"$t\"}"; echo
