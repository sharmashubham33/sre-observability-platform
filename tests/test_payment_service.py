"""Tests for the Payment Service."""

import pytest
from unittest.mock import patch
from fastapi.testclient import TestClient


@pytest.fixture
def client():
    """Create a test client with errors and slow payments disabled."""
    with patch.dict("os.environ", {
        "OTEL_EXPORTER_OTLP_ENDPOINT": "http://localhost:4317",
        "PAYMENT_ERROR_RATE": "0",
        "PAYMENT_LATENCY_BASE_MS": "1",
        "PAYMENT_LATENCY_JITTER_MS": "0",
        "PAYMENT_SLOW_CHANCE": "0",
    }):
        from sample_app_payment.main import app
        yield TestClient(app)


class TestHealthEndpoint:
    def test_health_returns_200(self, client):
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["service"] == "payment-service"


class TestProcessPayment:
    def test_payment_success(self, client):
        payload = {"order_id": "ORD-PAY-001", "amount": 99.99}
        response = client.post("/payments", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert data["order_id"] == "ORD-PAY-001"
        assert data["amount"] == 99.99
        assert data["status"] == "processed"
        assert data["transaction_id"].startswith("TXN-")

    def test_payment_invalid_payload(self, client):
        response = client.post("/payments", json={"bad": "data"})
        assert response.status_code == 422

    def test_payment_zero_amount(self, client):
        payload = {"order_id": "ORD-PAY-002", "amount": 0}
        response = client.post("/payments", json=payload)
        assert response.status_code == 200


class TestMetrics:
    def test_metrics_endpoint(self, client):
        response = client.get("/metrics")
        assert response.status_code == 200
