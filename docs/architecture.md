# Architecture

## System Overview

```mermaid
graph TB
    subgraph "Application Layer"
        AG[API Gateway<br/>:8000] --> OS[Order Service<br/>:8001]
        AG --> PS[Payment Service<br/>:8002]
    end

    subgraph "Custom Exporters"
        GE[Go Exporter<br/>Business Metrics<br/>:9100]
        PE[Python Exporter<br/>Infra Metrics<br/>:9101]
    end

    subgraph "Collection Layer"
        OC[OTel Collector<br/>:4317]
    end

    subgraph "Storage Layer"
        PR[Prometheus<br/>Metrics<br/>:9090]
        LK[Loki<br/>Logs<br/>:3100]
        TM[Tempo<br/>Traces<br/>:3200]
    end

    subgraph "Alerting"
        AM[Alertmanager<br/>:9093]
    end

    subgraph "Visualization"
        GR[Grafana<br/>:3000]
    end

    AG -->|OTLP traces + metrics| OC
    OS -->|OTLP traces + metrics| OC
    PS -->|OTLP traces + metrics| OC

    OC -->|traces| TM
    OC -->|metrics| PR
    OC -->|logs| LK

    PR -->|scrape /metrics| AG
    PR -->|scrape /metrics| OS
    PR -->|scrape /metrics| PS
    PR -->|scrape /metrics| GE
    PR -->|scrape /metrics| PE

    PR -->|fire alerts| AM

    GR -->|query| PR
    GR -->|query| LK
    GR -->|query| TM
```

## Data Flow

### Metrics (two paths)

1. **Pull path (Prometheus scrape):** Services expose `/metrics` endpoints with Prometheus client libraries. Prometheus scrapes these every 15 seconds. This is the primary metrics path.

2. **Push path (OTel):** Services send OTel metrics to the Collector, which remote-writes to Prometheus. This path handles metrics that are easier to push (like span-derived metrics from Tempo).

### Logs

Services write structured JSON to stdout. Docker captures these via the json-file log driver. In the Kubernetes deployment, a log collector (Promtail or OTel Collector) ships logs to Loki. Labels (service name, level) are indexed; log content is stored but not indexed.

### Traces

Services use OpenTelemetry SDK to create spans. Spans are sent to the OTel Collector via OTLP gRPC. The Collector batches and forwards to Tempo. Grafana queries Tempo and correlates traces with logs (via trace ID) and metrics (via exemplars).

## Cross-Signal Correlation

This is the key differentiator of this architecture. Each signal links to the others:

```
Metrics ──exemplar──> Traces ──traceID──> Logs
   ^                                        |
   └──────── derived metrics ───────────────┘
```

- **Metrics → Traces:** Prometheus exemplars embed trace IDs in metric samples. Click a datapoint in Grafana, jump to the exact trace.
- **Traces → Logs:** Loki's derived fields extract trace IDs from log lines. Click a trace, see all related logs.
- **Traces → Metrics:** Tempo's metrics generator creates RED metrics from trace data, visible in Prometheus.

## Port Reference

| Service | Port | Purpose |
|---|---|---|
| API Gateway | 8000 | HTTP API + /metrics |
| Order Service | 8001 | HTTP API + /metrics |
| Payment Service | 8002 | HTTP API + /metrics |
| Go Exporter | 9100 | Business metrics |
| Python Exporter | 9101 | Infrastructure metrics |
| Prometheus | 9090 | Metrics storage + query |
| Alertmanager | 9093 | Alert routing |
| Loki | 3100 | Log storage + query |
| Tempo | 3200 | Trace storage + query |
| OTel Collector | 4317 | OTLP gRPC receiver |
| Grafana | 3000 | Dashboards |
