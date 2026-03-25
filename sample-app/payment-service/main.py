"""Payment Service - Handles payment processing.

Higher error rate and latency variance than order-service,
making it the primary driver of SLO burn in demos.
"""

import logging
import os
import random
import time

from fastapi import FastAPI, HTTPException
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.sdk.resources import Resource
from prometheus_client import Counter, Histogram, generate_latest
from starlette.responses import Response
from pydantic import BaseModel

# --- Config ---
SERVICE_NAME = "payment-service"
OTEL_ENDPOINT = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://otel-collector:4317")
ERROR_RATE = float(os.getenv("PAYMENT_ERROR_RATE", "0.05"))  # 5% default — higher than order-service
LATENCY_BASE_MS = int(os.getenv("PAYMENT_LATENCY_BASE_MS", "100"))
LATENCY_JITTER_MS = int(os.getenv("PAYMENT_LATENCY_JITTER_MS", "80"))
# Occasionally simulate a slow payment gateway
SLOW_PAYMENT_CHANCE = float(os.getenv("PAYMENT_SLOW_CHANCE", "0.03"))
SLOW_PAYMENT_MS = int(os.getenv("PAYMENT_SLOW_MS", "3000"))

# --- Logging ---
logging.basicConfig(
    level=logging.INFO,
    format='{"time":"%(asctime)s","service":"payment-service","level":"%(levelname)s","message":"%(message)s"}',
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
    "payment_requests_total", "Total payment requests", ["method", "endpoint", "status"]
)
REQUEST_LATENCY = Histogram(
    "payment_request_duration_seconds",
    "Payment request latency",
    ["method", "endpoint"],
    buckets=[0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0],
)
PAYMENT_AMOUNT = Histogram(
    "payment_amount_dollars",
    "Payment amounts processed",
    buckets=[10, 25, 50, 100, 250, 500, 1000],
)


class PaymentRequest(BaseModel):
    order_id: str
    amount: float


app = FastAPI(title="Payment Service", version="1.0.0")
FastAPIInstrumentor.instrument_app(app)


@app.get("/health")
async def health():
    return {"status": "healthy", "service": SERVICE_NAME}


@app.post("/payments")
async def process_payment(req: PaymentRequest):
    """Process a payment with simulated latency spikes and failures."""
    start = time.monotonic()

    with tracer.start_as_current_span("process_payment") as span:
        span.set_attribute("payment.order_id", req.order_id)
        span.set_attribute("payment.amount", req.amount)

        PAYMENT_AMOUNT.observe(req.amount)

        # Simulate processing latency
        if random.random() < SLOW_PAYMENT_CHANCE:
            # Occasional slow gateway call
            latency = SLOW_PAYMENT_MS / 1000.0
            span.set_attribute("payment.slow_gateway", True)
            logger.warning(f"Slow payment gateway for order {req.order_id}")
        else:
            latency = (LATENCY_BASE_MS + random.randint(-LATENCY_JITTER_MS, LATENCY_JITTER_MS)) / 1000.0

        time.sleep(max(0.01, latency))

        # Simulate failures
        if random.random() < ERROR_RATE:
            duration = time.monotonic() - start
            REQUEST_COUNT.labels(method="POST", endpoint="/payments", status="500").inc()
            REQUEST_LATENCY.labels(method="POST", endpoint="/payments").observe(duration)
            span.set_attribute("error", True)

            # Vary error types for realistic traces
            error_type = random.choice(["gateway_timeout", "insufficient_funds", "fraud_check_failed"])
            span.set_attribute("payment.error_type", error_type)
            logger.error(f"Payment failed for order {req.order_id}: {error_type}")
            raise HTTPException(status_code=500, detail=f"Payment failed: {error_type}")

        duration = time.monotonic() - start
        REQUEST_COUNT.labels(method="POST", endpoint="/payments", status="200").inc()
        REQUEST_LATENCY.labels(method="POST", endpoint="/payments").observe(duration)
        logger.info(f"Payment ${req.amount:.2f} processed for order {req.order_id} in {duration:.3f}s")

        return {
            "order_id": req.order_id,
            "amount": req.amount,
            "status": "processed",
            "transaction_id": f"TXN-{random.randint(100000, 999999)}",
        }


@app.get("/metrics")
async def prometheus_metrics():
    return Response(content=generate_latest(), media_type="text/plain")
