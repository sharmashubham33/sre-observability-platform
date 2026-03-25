"""Order Service - Handles order creation and retrieval.

Simulates realistic latency patterns and configurable error rates
for demonstrating SLO burn rate alerting.
"""

import logging
import os
import random
import time
from typing import Dict

from fastapi import FastAPI, HTTPException
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.sdk.resources import Resource
from prometheus_client import Counter, Histogram, Gauge, generate_latest
from starlette.responses import Response
from pydantic import BaseModel

# --- Config ---
SERVICE_NAME = "order-service"
OTEL_ENDPOINT = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://otel-collector:4317")
ERROR_RATE = float(os.getenv("ORDER_ERROR_RATE", "0.02"))  # 2% default
LATENCY_BASE_MS = int(os.getenv("ORDER_LATENCY_BASE_MS", "50"))
LATENCY_JITTER_MS = int(os.getenv("ORDER_LATENCY_JITTER_MS", "30"))

# --- Logging ---
logging.basicConfig(
    level=logging.INFO,
    format='{"time":"%(asctime)s","service":"order-service","level":"%(levelname)s","message":"%(message)s"}',
)
logger = logging.getLogger(__name__)

# --- OpenTelemetry ---
resource = Resource.create({"service.name": SERVICE_NAME})
tracer_provider = TracerProvider(resource=resource)
tracer_provider.add_span_processor(
    BatchSpanProcessor(OTLPSpanExporter(endpoint=OTEL_ENDPOINT, insecure=True))
)
trace.set_tracer_provider(tracer_provider)
tracer = trace.get_tracer(__name__)

# --- Prometheus metrics ---
REQUEST_COUNT = Counter(
    "order_requests_total", "Total requests", ["method", "endpoint", "status"]
)
REQUEST_LATENCY = Histogram(
    "order_request_duration_seconds",
    "Request latency",
    ["method", "endpoint"],
    buckets=[0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0],
)
ORDERS_IN_PROGRESS = Gauge("order_in_progress", "Orders currently being processed")
ORDERS_TOTAL = Counter("orders_created_total", "Total orders created", ["status"])

# --- In-memory store ---
orders_db: Dict[str, dict] = {}


class OrderRequest(BaseModel):
    order_id: str
    items: list


app = FastAPI(title="Order Service", version="1.0.0")
FastAPIInstrumentor.instrument_app(app)


@app.get("/health")
async def health():
    return {"status": "healthy", "service": SERVICE_NAME}


@app.post("/orders")
async def create_order(req: OrderRequest):
    """Create a new order with simulated latency and errors."""
    start = time.monotonic()
    ORDERS_IN_PROGRESS.inc()

    with tracer.start_as_current_span("process_order") as span:
        span.set_attribute("order.id", req.order_id)
        span.set_attribute("order.item_count", len(req.items))

        # Simulate processing latency
        latency = (LATENCY_BASE_MS + random.randint(-LATENCY_JITTER_MS, LATENCY_JITTER_MS)) / 1000.0
        time.sleep(max(0.005, latency))

        # Simulate errors based on configured rate
        if random.random() < ERROR_RATE:
            ORDERS_IN_PROGRESS.dec()
            duration = time.monotonic() - start
            REQUEST_COUNT.labels(method="POST", endpoint="/orders", status="500").inc()
            REQUEST_LATENCY.labels(method="POST", endpoint="/orders").observe(duration)
            ORDERS_TOTAL.labels(status="failed").inc()
            logger.error(f"Order {req.order_id} failed (simulated error)")
            span.set_attribute("error", True)
            raise HTTPException(status_code=500, detail="Internal processing error")

        order = {
            "order_id": req.order_id,
            "items": req.items,
            "status": "created",
            "created_at": time.time(),
        }
        orders_db[req.order_id] = order

        ORDERS_IN_PROGRESS.dec()
        duration = time.monotonic() - start
        REQUEST_COUNT.labels(method="POST", endpoint="/orders", status="200").inc()
        REQUEST_LATENCY.labels(method="POST", endpoint="/orders").observe(duration)
        ORDERS_TOTAL.labels(status="success").inc()
        logger.info(f"Order {req.order_id} created with {len(req.items)} items in {duration:.3f}s")
        return order


@app.get("/orders/{order_id}")
async def get_order(order_id: str):
    """Retrieve an order by ID."""
    start = time.monotonic()
    with tracer.start_as_current_span("get_order") as span:
        span.set_attribute("order.id", order_id)

        # Small read latency
        time.sleep(random.uniform(0.002, 0.01))

        order = orders_db.get(order_id)
        duration = time.monotonic() - start
        if order is None:
            REQUEST_COUNT.labels(method="GET", endpoint="/orders", status="404").inc()
            REQUEST_LATENCY.labels(method="GET", endpoint="/orders").observe(duration)
            raise HTTPException(status_code=404, detail="Order not found")

        REQUEST_COUNT.labels(method="GET", endpoint="/orders", status="200").inc()
        REQUEST_LATENCY.labels(method="GET", endpoint="/orders").observe(duration)
        return order


@app.get("/metrics")
async def prometheus_metrics():
    return Response(content=generate_latest(), media_type="text/plain")
