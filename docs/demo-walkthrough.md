# Demo Walkthrough

Follow these steps to demonstrate the full observability platform. Each step builds on the previous one.

## Prerequisites

- Docker and Docker Compose installed
- Ports 3000, 8000-8002, 9090, 9093 available
- Python 3.x with pip (for load generator)

## Step 1: Start the Stack

```bash
make up
```

Wait ~30 seconds for all services to initialize. Verify everything is healthy:

```bash
make health
```

Expected output: all services showing "healthy" or "UP."

## Step 2: Open Grafana

Go to http://localhost:3000 (login: admin/admin).

You'll see four pre-provisioned dashboards:
1. **SLO Error Budget Dashboard** -- the main SRE view
2. **Golden Signals (RED/USE)** -- real-time health
3. **Service Dependency Map** -- request flow from traces
4. **Logs + Traces Correlation** -- cross-signal investigation

## Step 3: Generate Normal Traffic

In a new terminal:

```bash
make load
```

This sends ~10 requests/second to the API Gateway. Within 30 seconds, you should see:

- **Golden Signals:** Request rate climbing, latency settling, low error rate
- **SLO Dashboard:** Availability gauges at 99%+, error budget near 100%
- **Logs:** Structured JSON logs flowing from all services

Let this run for 2-3 minutes to establish a baseline.

## Step 4: Demonstrate SLO Burn Rate (the impressive part)

Open the SLO Error Budget Dashboard. Keep the load generator running and open a second terminal:

```bash
make chaos-kill
```

This kills the payment service. Watch the dashboards:

1. **First 30 seconds:** Error rate spikes on the Golden Signals dashboard
2. **After 1 minute:** SLO gauges drop below target
3. **After 2 minutes:** Burn rate crosses the 14.4x critical line
4. **Alertmanager** (http://localhost:9093): Burn rate alert fires

Explain to the interviewer: "The alert didn't fire on a simple error threshold. It fired because at this error rate, our 30-day error budget would be exhausted in about 2 hours. That's the difference between SLO-driven alerting and traditional monitoring."

## Step 5: Restore and Show Recovery

```bash
make chaos-restore
```

Watch the dashboards recover:
- Error rate drops back to baseline
- SLO gauges climb back to green
- Burn rate drops below the threshold lines
- Alertmanager shows the alert resolved

## Step 6: Show Latency Impact

```bash
make chaos-latency
```

This injects 3-second latency into the payment service. Watch:
- **Golden Signals:** P99 latency spikes
- **SLO Dashboard:** Latency SLI drops below target
- **Service Map:** Payment service shows elevated latency
- **Traces:** Individual traces show the slow payment span

## Step 7: Show Cross-Signal Correlation

This is the "wow" moment. In Grafana:

1. Go to the **Golden Signals** dashboard
2. Click on a metric datapoint with high latency
3. If exemplars are working, click the trace link
4. You're now in **Tempo** viewing the distributed trace
5. Click "Logs for this span" to see correlated logs from **Loki**

Walk the interviewer through: "In a real incident, I go from a metric spike to the exact trace that caused it to the log line with the error message. Three clicks, three different data sources, all connected."

## Step 8: Clean Up

```bash
make clean
```
