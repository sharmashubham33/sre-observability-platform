# Design Document: SRE Observability Platform

## Problem Statement

Our Kubernetes microservices lack unified observability. When incidents happen, engineers jump between separate tools for metrics, logs, and traces with no correlation between them. We have no formal SLOs, so "is the system healthy?" is answered by gut feeling rather than data. Alert fatigue is high because thresholds are arbitrary.

## Goals

1. Unified observability across metrics, logs, and traces with cross-signal correlation
2. SLO-driven alerting that pages based on customer impact, not arbitrary thresholds
3. Error budget tracking to balance feature velocity against reliability
4. Custom business metrics beyond HTTP status codes

## Non-Goals

- Replacing APM vendors for production (this is a reference architecture)
- Multi-cluster federation
- Long-term storage optimization

## Architecture Decision: Why This Stack

### Prometheus over Datadog/New Relic

We chose Prometheus because it's the CNCF standard for Kubernetes metrics. It uses a pull model, which works better in dynamic environments where pods come and go. Push-based systems (StatsD, Datadog agent) require each service to know where to send data. With Prometheus, services just expose a `/metrics` endpoint and Prometheus discovers them via Kubernetes service discovery.

Trade-off: Prometheus doesn't scale horizontally natively. For production at scale, we'd add Thanos or Cortex for long-term storage and multi-cluster querying.

### Loki over Elasticsearch

Loki indexes only labels (service name, severity), not the full log text. This makes it 10-100x cheaper to run than Elasticsearch for the same log volume. The trade-off is that full-text search is slower since it scans log lines at query time. For SRE use cases where you're usually filtering by service + time window, this is the right trade-off.

### Tempo over Jaeger

Tempo stores traces in object storage (S3/GCS) without indexing, which makes it extremely cost-effective. Jaeger requires Elasticsearch or Cassandra as a backend. For our volume, Tempo is simpler to operate. Trade-off: Tempo's search is slower for ad-hoc trace discovery, but the Grafana integration compensates by letting you jump from metrics/logs directly to traces.

### OpenTelemetry Collector as a middleman

Services send telemetry to the OTel Collector, not directly to backends. This gives us:
- Backend portability: switch from Tempo to Jaeger without changing any service code
- Processing pipeline: enrich, batch, filter telemetry centrally
- Fan-out: send the same data to multiple backends for testing

### Multi-window burn rate over simple threshold alerts

Simple threshold alerts ("error rate > 5%") are either too noisy (fire on brief spikes) or too slow (miss gradual degradation). Multi-window burn rate alerting from Google's SRE Workbook solves both:
- A short window (5m) catches sudden spikes
- A long window (1h) confirms it's sustained
- Both must fire to page, reducing false positives by ~90%

## Alternatives Considered

| Decision | Alternative | Why we didn't choose it |
|---|---|---|
| Prometheus | Datadog | Vendor lock-in, cost at scale, not open-source |
| Loki | Elasticsearch | Over-engineered for our use case, expensive to operate |
| Tempo | Jaeger | Requires additional database (Cassandra/ES), more operational overhead |
| OTel Collector | Direct instrumentation | Tight coupling to backends, no central processing |
| Burn rate alerts | Static thresholds | Too noisy or too slow, doesn't account for error budgets |

## Security Considerations

- Grafana runs with anonymous read-only access for the demo; production requires SSO
- No secrets in config files; all sensitive values via environment variables
- Prometheus RBAC uses least-privilege ServiceAccount
- OTel Collector memory-limited to prevent OOM from bad actors
