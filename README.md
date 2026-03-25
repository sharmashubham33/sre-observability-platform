# SRE Observability Platform with SLO-Driven Alerting

A production-grade observability stack for Kubernetes microservices implementing metrics (Prometheus), logs (Loki), and traces (OpenTelemetry/Tempo) with SLI/SLO definitions, error budget burn-rate dashboards, and automated alerting.

## What This Is

A reference architecture that demonstrates how SRE teams build and operate observability systems. It includes:

- Three instrumented microservices (API Gateway, Order Service, Payment Service)
- Full observability stack (Prometheus + Loki + Tempo + Grafana + OTel Collector)
- Custom Prometheus exporters in Go and Python for business/infrastructure metrics
- SLO definitions with multi-window burn rate alerting from the Google SRE Workbook
- Pre-built Grafana dashboards (SLO error budget, golden signals, service map, log-trace correlation)
- Load generator with traffic scenarios (normal, spike, degradation)
- Chaos scripts to simulate outages and latency injection
- Kubernetes manifests for production deployment reference

## Quick Start

```bash
# Start the full stack
make up

# Wait 30 seconds, then verify health
make health

# Generate traffic (in a new terminal)
make load

# Open Grafana
# http://localhost:3000  (admin/admin)
```

## Architecture

```mermaid
graph TB
    subgraph Application Layer
        AG[API Gateway :8000] --> OS[Order Service :8001]
        AG --> PS[Payment Service :8002]
    end

    subgraph Custom Exporters
        GE[Go Exporter - Business Metrics]
        PE[Python Exporter - Infra Metrics]
    end

    AG -->|OTLP| OC[OTel Collector]
    OS -->|OTLP| OC
    PS -->|OTLP| OC
    OC -->|traces| TM[Tempo]
    OC -->|metrics| PR[Prometheus]
    OC -->|logs| LK[Loki]
    PR -->|scrape /metrics| AG
    PR -->|scrape /metrics| OS
    PR -->|scrape /metrics| PS
    PR -->|scrape /metrics| GE
    PR -->|scrape /metrics| PE
    PR -->|fire alerts| AM[Alertmanager]
    GR[Grafana :3000] -->|query| PR
    GR -->|query| LK
    GR -->|query| TM
```

See [docs/architecture.md](docs/architecture.md) for detailed data flow explanations.

## Dashboards

| Dashboard | What It Shows |
|---|---|
| **SLO Error Budget** | Availability/latency SLIs, error budget remaining, burn rate over time |
| **Golden Signals** | Rate, errors, duration, saturation (RED/USE) for all services |
| **Service Map** | Request flow between services derived from distributed traces |
| **Logs + Traces** | Correlated error logs with clickable trace IDs |

## Demo Scenarios

```bash
# Normal traffic — dashboards should stay green
make load

# Kill a service — watch SLO burn rate spike
make chaos-kill

# Inject latency — watch P99 and latency SLI react
make chaos-latency

# Restore everything
make chaos-restore
```

See [docs/demo-walkthrough.md](docs/demo-walkthrough.md) for a step-by-step demo script.

## Key Design Decisions

| Decision | Rationale |
|---|---|
| Prometheus pull model | Better for dynamic K8s environments than push-based alternatives |
| Loki over Elasticsearch | 10-100x cheaper for same log volume; only indexes labels, not content |
| Tempo over Jaeger | Object-storage-native, no external database required |
| OTel Collector as middleware | Decouples services from backends; central processing and fan-out |
| Multi-window burn rate alerts | Catches both sudden spikes and gradual degradation with low false positive rate |

Full rationale in [docs/design-doc.md](docs/design-doc.md).

## SLO Definitions

| Service | Availability SLO | Latency SLO | Error Budget (monthly) |
|---|---|---|---|
| API Gateway | 99.9% | 99% < 500ms | 43 minutes |
| Order Service | 99.5% | 99% < 250ms | 3.6 hours |
| Payment Service | 99.5% | 95% < 1000ms | 3.6 hours |

Different targets reflect different business impact and dependency profiles. See [docs/slo-philosophy.md](docs/slo-philosophy.md).

## Project Structure

```
├── sample-app/              # Three instrumented microservices
│   ├── api-gateway/         # FastAPI + OTel + Prometheus client
│   ├── order-service/       # Configurable error rate + latency
│   └── payment-service/     # Higher error rate, simulates payment gateway
├── exporters/
│   ├── go-exporter/         # Business metrics (users, queues, cache, DB pool)
│   └── python-exporter/     # Infra metrics (queues, jobs, deps, certs, disk)
├── prometheus/
│   ├── prometheus.yml       # Scrape config
│   ├── recording-rules.yml  # Pre-computed SLI queries
│   └── alerts/              # Burn rate + infrastructure alert rules
├── alertmanager/            # Alert routing with severity-based receivers
├── loki/                    # Log aggregation config
├── tempo/                   # Distributed tracing config
├── otel/                    # OpenTelemetry Collector pipeline config
├── grafana/
│   ├── provisioning/        # Datasource + dashboard auto-provisioning
│   └── dashboards/          # 4 pre-built dashboard JSONs
├── kubernetes/              # K8s manifests (production reference)
├── slo/                     # SLO definitions + error budget policy
├── loadgen/                 # Traffic generator with scenarios
├── chaos/                   # Outage + latency injection scripts
├── docs/                    # Design doc, architecture, SLO philosophy
├── tests/                   # Unit tests
├── docker-compose.yml       # Full stack wiring
└── Makefile                 # All commands
```

## Technologies

- **Languages:** Python (FastAPI), Go
- **Metrics:** Prometheus, custom exporters, recording rules
- **Logs:** Grafana Loki
- **Traces:** OpenTelemetry SDK + Collector, Grafana Tempo
- **Visualization:** Grafana with provisioned dashboards
- **Alerting:** Alertmanager with burn rate rules
- **Orchestration:** Docker Compose (dev), Kubernetes manifests (prod reference)

## Documentation

- [Design Document](docs/design-doc.md) -- problem statement, architecture decisions, trade-offs
- [Architecture](docs/architecture.md) -- system diagrams and data flow
- [SLO Philosophy](docs/slo-philosophy.md) -- why burn rate, not thresholds
- [Demo Walkthrough](docs/demo-walkthrough.md) -- step-by-step demo script
- [Incident Simulation](docs/incident-simulation.md) -- diagnosing a real incident with this platform
