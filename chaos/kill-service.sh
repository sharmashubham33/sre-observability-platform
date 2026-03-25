#!/bin/bash
# Kill a service to simulate an outage.
# Demonstrates: SLO burn rate spike, alerting, error budget consumption.
#
# Usage:
#   ./chaos/kill-service.sh payment-service    # kill payment service
#   ./chaos/kill-service.sh order-service      # kill order service
#   ./chaos/kill-service.sh --restore          # bring everything back

set -euo pipefail

SERVICE="${1:-payment-service}"
COMPOSE_FILE="docker-compose.yml"

if [ "$SERVICE" = "--restore" ]; then
    echo "[chaos] Restoring all services..."
    docker compose -f "$COMPOSE_FILE" up -d order-service payment-service
    echo "[chaos] All services restored. Watch dashboards recover."
    exit 0
fi

echo "============================================"
echo " CHAOS: Killing $SERVICE"
echo "============================================"
echo ""
echo "What to watch:"
echo "  1. SLO Error Budget dashboard — budget will start burning"
echo "  2. Golden Signals — error rate will spike"
echo "  3. Alertmanager — burn rate alert should fire within 2 minutes"
echo "  4. Logs dashboard — error logs from api-gateway"
echo ""
echo "Open Grafana: http://localhost:3000"
echo ""
echo "Killing $SERVICE in 3 seconds... (Ctrl+C to abort)"
sleep 3

docker compose -f "$COMPOSE_FILE" stop "$SERVICE"

echo ""
echo "[chaos] $SERVICE is down."
echo "[chaos] Run './chaos/kill-service.sh --restore' to bring it back."
echo "[chaos] Watch the SLO dashboard at http://localhost:3000/d/slo-error-budget"
