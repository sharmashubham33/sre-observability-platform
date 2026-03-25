#!/bin/bash
# Inject latency into a service by changing its environment variables.
# Demonstrates: latency SLO burn, P99 spike on dashboards.
#
# Usage:
#   ./chaos/inject-latency.sh payment-service 3000    # 3s base latency
#   ./chaos/inject-latency.sh order-service 2000      # 2s base latency
#   ./chaos/inject-latency.sh --restore               # reset to defaults

set -euo pipefail

SERVICE="${1:-payment-service}"
LATENCY_MS="${2:-3000}"
COMPOSE_FILE="docker-compose.yml"

if [ "$SERVICE" = "--restore" ]; then
    echo "[chaos] Restoring default latency settings..."
    docker compose -f "$COMPOSE_FILE" up -d \
        -e PAYMENT_LATENCY_BASE_MS=100 \
        -e ORDER_LATENCY_BASE_MS=50 \
        payment-service order-service
    echo "[chaos] Default latencies restored."
    exit 0
fi

echo "============================================"
echo " CHAOS: Injecting ${LATENCY_MS}ms latency into $SERVICE"
echo "============================================"
echo ""
echo "What to watch:"
echo "  1. Golden Signals — Duration panel will show P99 spike"
echo "  2. SLO Dashboard — Latency SLI will drop below threshold"
echo "  3. Service Map — inter-service latency will increase"
echo "  4. Traces — individual traces will show slow spans"
echo ""
echo "Open Grafana: http://localhost:3000"
echo ""

# Determine the correct env var based on service
if [ "$SERVICE" = "payment-service" ]; then
    ENV_VAR="PAYMENT_LATENCY_BASE_MS"
elif [ "$SERVICE" = "order-service" ]; then
    ENV_VAR="ORDER_LATENCY_BASE_MS"
else
    echo "Unknown service: $SERVICE"
    exit 1
fi

echo "Setting $ENV_VAR=$LATENCY_MS and restarting $SERVICE..."

docker compose -f "$COMPOSE_FILE" stop "$SERVICE"
export "$ENV_VAR=$LATENCY_MS"
docker compose -f "$COMPOSE_FILE" up -d "$SERVICE"

echo ""
echo "[chaos] $SERVICE now has ${LATENCY_MS}ms base latency."
echo "[chaos] Run './chaos/inject-latency.sh --restore' to reset."
echo "[chaos] Watch the Golden Signals dashboard: http://localhost:3000/d/golden-signals"
