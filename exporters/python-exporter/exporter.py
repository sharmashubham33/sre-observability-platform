"""Custom Python Prometheus exporter for infrastructure metrics.

Exposes metrics that represent the operational health of supporting
infrastructure — the kind of metrics an SRE team would build custom
exporters for when off-the-shelf solutions don't cover their needs.

Metrics:
- Message queue depth and consumer lag
- Background job processing rates and durations
- External API dependency health and latency
- Certificate expiry countdown
"""

import math
import os
import random
import time
import threading

from prometheus_client import (
    Counter,
    Gauge,
    Histogram,
    Info,
    start_http_server,
    generate_latest,
)

# --- Metrics ---

# Message queue metrics
queue_messages_total = Counter(
    "infra_queue_messages_total",
    "Total messages processed from queues",
    ["queue", "status"],
)
queue_consumer_lag = Gauge(
    "infra_queue_consumer_lag",
    "Consumer lag in number of messages",
    ["queue"],
)

# Background job metrics
job_duration = Histogram(
    "infra_job_duration_seconds",
    "Background job processing duration",
    ["job_type"],
    buckets=[0.1, 0.5, 1.0, 5.0, 10.0, 30.0, 60.0, 120.0],
)
job_failures_total = Counter(
    "infra_job_failures_total",
    "Total background job failures",
    ["job_type", "error_type"],
)

# External dependency metrics
dependency_up = Gauge(
    "infra_dependency_up",
    "Whether an external dependency is reachable (1=up, 0=down)",
    ["dependency"],
)
dependency_latency = Gauge(
    "infra_dependency_latency_seconds",
    "Latency to external dependencies",
    ["dependency"],
)

# Certificate expiry
cert_expiry_days = Gauge(
    "infra_cert_expiry_days",
    "Days until certificate expires",
    ["domain"],
)

# Disk usage (for services not covered by node_exporter)
disk_usage_percent = Gauge(
    "infra_disk_usage_percent",
    "Disk usage percentage",
    ["mount_point"],
)

exporter_info = Info("infra_exporter", "Information about this exporter")


def simulate_metrics():
    """Generate realistic infrastructure metrics on a loop."""
    exporter_info.info({
        "version": "1.0.0",
        "environment": os.getenv("ENVIRONMENT", "demo"),
    })

    start_time = time.time()

    while True:
        elapsed = time.time() - start_time

        # Queue metrics: orders queue has steady throughput, events queue is bursty
        for _ in range(random.randint(5, 20)):
            queue_messages_total.labels(queue="orders", status="processed").inc()
        for _ in range(random.randint(0, 30)):
            queue_messages_total.labels(queue="events", status="processed").inc()
        if random.random() < 0.02:
            queue_messages_total.labels(queue="orders", status="dead_letter").inc()

        # Consumer lag: orders is well-behaved, events occasionally falls behind
        queue_consumer_lag.labels(queue="orders").set(max(0, random.gauss(5, 3)))
        events_lag = max(0, random.gauss(20, 15))
        if random.random() < 0.05:
            events_lag = random.uniform(100, 500)  # occasional spike
        queue_consumer_lag.labels(queue="events").set(events_lag)

        # Background jobs
        for job_type in ["email_send", "report_gen", "data_sync"]:
            base_duration = {"email_send": 0.5, "report_gen": 10.0, "data_sync": 30.0}[job_type]
            duration = max(0.01, random.gauss(base_duration, base_duration * 0.3))
            job_duration.labels(job_type=job_type).observe(duration)

            if random.random() < 0.01:
                error = random.choice(["timeout", "connection_refused", "rate_limited"])
                job_failures_total.labels(job_type=job_type, error_type=error).inc()

        # External dependencies: mostly healthy, occasional blips
        for dep in ["stripe_api", "sendgrid", "s3"]:
            is_up = 1 if random.random() > 0.005 else 0
            dependency_up.labels(dependency=dep).set(is_up)
            base_latency = {"stripe_api": 0.15, "sendgrid": 0.08, "s3": 0.03}[dep]
            latency = max(0.001, random.gauss(base_latency, base_latency * 0.4))
            dependency_latency.labels(dependency=dep).set(latency)

        # Cert expiry: countdown (resets every ~5 min for demo)
        cycle = (elapsed % 300) / 300  # 0 to 1 over 5 minutes
        cert_expiry_days.labels(domain="api.example.com").set(max(0, 90 * (1 - cycle)))
        cert_expiry_days.labels(domain="app.example.com").set(max(0, 45 * (1 - cycle * 0.5)))

        # Disk usage: slowly climbing
        disk_usage_percent.labels(mount_point="/data").set(
            min(95, 40 + 20 * math.sin(elapsed / 120) + random.uniform(-2, 2))
        )
        disk_usage_percent.labels(mount_point="/logs").set(
            min(95, 55 + 15 * math.sin(elapsed / 90) + random.uniform(-3, 3))
        )

        time.sleep(5)


def main():
    port = int(os.getenv("EXPORTER_PORT", "9101"))
    start_http_server(port)
    print(f"Python infrastructure exporter listening on :{port}")
    simulate_metrics()


if __name__ == "__main__":
    main()
