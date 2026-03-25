"""API Gateway - Entry point for the microservice demo.

Routes requests to order-service and payment-service.
Instrumented with OpenTelemetry for traces, metrics, and structured logging.
"""

import logging
import os
import time
import random

import httpx
from fastapi import FastAPI, HTTPException
from opentelemetry import trace, metrics
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.resources import Resource
from prometheus_client import Counter, Histogram, generate_latest
from starlette.responses import Response

# --- Config ---
SERVICE_NAME = "api-gateway"
OTEL_ENDPOINT = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://otel-collector:4317")
ORDER_SERVICE_URL = os.getenv("ORDER_SERVICE_URL", "http://order-service:8001")
PAYMENT_SERVICE_URL = os.getenv("PAYMENT_SERVICE_URL", "http://payment-service:8002")

# --- Structured logging ---
logging.basicConfig(
    level=logging.INFO,
    format='{"time":"%(asctime)s","service":"api-gateway","level":"%(levelname)s","message":"%(message)s"}',
)
logger = logging.getLogger(__name__)

# --- OpenTelemetry setup ---
resource = Resource.create({"service.name": SERVICE_NAME})

tracer_provider = TracerProvider(resource=resource)
tracer_provider.add_span_processor(
    BatchSpanProcessor(OTLPSpanExporter(endpoint=OTEL_ENDPOINT, insecure=True))
)
trace.set_tracer_provider(tracer_provider)
tracer = trace.get_tracer(__name__)

metric_reader = PeriodicExportingMetricReader(
    OTLPMetricExporter(endpoint=OTEL_ENDPOINT, insecure=True),
    export_interval_millis=5000,
)
meter_provider = MeterProvider(resource=resource, metric_readers=[metric_reader])
metrics.set_meter_provider(meter_provider)

# --- Prometheus metrics (scraped by Prometheus directly) ---
REQUEST_COUNT = Counter(
    "gateway_requests_total",
    "Total requests to api-gateway",
    ["method", "endpoint", "status"],
)
REQUEST_LATENCY = Histogram(
    "gateway_request_duration_seconds",
    "Request latency in seconds",
    ["method", "endpoint"],
    buckets=[0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0],
)

# --- App ---
app = FastAPI(title="API Gateway", version="1.0.0")
FastAPIInstrumentor.instrument_app(app)
HTTPXClientInstrumentor().instrument()


@app.get("/health")
async def health():
    return {"status": "healthy", "service": SERVICE_NAME}


@app.post("/orders")
async def create_order():
    """Create an order by calling order-service, then payment-service."""
    start = time.monotonic()
    with tracer.start_as_current_span("create_order_flow") as span:
        order_id = f"ORD-{random.randint(10000, 99999)}"
        span.set_attribute("order.id", order_id)
        logger.info(f"Processing order {order_id}")

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                # Step 1: Create order
                order_resp = await client.post(
                    f"{ORDER_SERVICE_URL}/orders",
                    json={"order_id": order_id, "items": ["item-1", "item-2"]},
                )
                if order_resp.status_code != 200:
                    raise HTTPException(status_code=502, detail="Order service failed")

                # Step 2: Process payment
                payment_resp = await client.post(
                    f"{PAYMENT_SERVICE_URL}/payments",
                    json={"order_id": order_id, "amount": round(random.uniform(10, 500), 2)},
                )
                if payment_resp.status_code != 200:
                    raise HTTPException(status_code=502, detail="Payment service failed")

            duration = time.monotonic() - start
            REQUEST_COUNT.labels(method="POST", endpoint="/orders", status="200").inc()
            REQUEST_LATENCY.labels(method="POST", endpoint="/orders").observe(duration)
            logger.info(f"Order {order_id} completed in {duration:.3f}s")
            return {
                "order_id": order_id,
                "status": "completed",
                "order": order_resp.json(),
                "payment": payment_resp.json(),
            }

        except httpx.RequestError as e:
            duration = time.monotonic() - start
            REQUEST_COUNT.labels(method="POST", endpoint="/orders", status="503").inc()
            REQUEST_LATENCY.labels(method="POST", endpoint="/orders").observe(duration)
            logger.error(f"Downstream service error: {e}")
            raise HTTPException(status_code=503, detail=f"Downstream service unavailable: {e}")


@app.get("/orders/{order_id}")
async def get_order(order_id: str):
    """Fetch an order from order-service."""
    start = time.monotonic()
    with tracer.start_as_current_span("get_order") as span:
        span.set_attribute("order.id", order_id)
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.get(f"{ORDER_SERVICE_URL}/orders/{order_id}")
            duration = time.monotonic() - start
            REQUEST_COUNT.labels(method="GET", endpoint="/orders", status=str(resp.status_code)).inc()
            REQUEST_LATENCY.labels(method="GET", endpoint="/orders").observe(duration)
            return resp.json()
        except httpx.RequestError as e:
            REQUEST_COUNT.labels(method="GET", endpoint="/orders", status="503").inc()
            raise HTTPException(status_code=503, detail=str(e))


@app.get("/metrics")
async def prometheus_metrics():
    """Expose Prometheus metrics endpoint."""
    return Response(content=generate_latest(), media_type="text/plain")
