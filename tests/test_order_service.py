"""Tests for the Order Service."""

import pytest
from unittest.mock import patch
from fastapi.testclient import TestClient


@pytest.fixture
def client():
    """Create a test client with OTel disabled."""
    with patch.dict("os.environ", {
        "OTEL_EXPORTER_OTLP_ENDPOINT": "http://localhost:4317",
        "ORDER_ERROR_RATE": "0",
        "ORDER_LATENCY_BASE_MS": "1",
        "ORDER_LATENCY_JITTER_MS": "0",
    }):
        # Must import after patching env to avoid OTel connection errors
        from sample_app_order.main import app
        yield TestClient(app)


@pytest.fixture
def failing_client():
    """Create a test client with 100% error rate."""
    with patch.dict("os.environ", {
        "OTEL_EXPORTER_OTLP_ENDPOINT": "http://localhost:4317",
        "ORDER_ERROR_RATE": "1.0",
        "ORDER_LATENCY_BASE_MS": "1",
        "ORDER_LATENCY_JITTER_MS": "0",
    }):
        from sample_app_order.main import app
        yield TestClient(app)


class TestHealthEndpoint:
    def test_health_returns_200(self, client):
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["service"] == "order-service"


class TestCreateOrder:
    def test_create_order_success(self, client):
        payload = {"order_id": "ORD-TEST-001", "items": ["item-a", "item-b"]}
        response = client.post("/orders", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert data["order_id"] == "ORD-TEST-001"
        assert data["status"] == "created"
        assert data["items"] == ["item-a", "item-b"]

    def test_create_order_stores_in_db(self, client):
        payload = {"order_id": "ORD-TEST-002", "items": ["item-x"]}
        client.post("/orders", json=payload)
        response = client.get("/orders/ORD-TEST-002")
        assert response.status_code == 200
        assert response.json()["order_id"] == "ORD-TEST-002"

    def test_create_order_invalid_payload(self, client):
        response = client.post("/orders", json={"bad": "data"})
        assert response.status_code == 422


class TestGetOrder:
    def test_get_nonexistent_order(self, client):
        response = client.get("/orders/DOES-NOT-EXIST")
        assert response.status_code == 404

    def test_get_order_returns_correct_data(self, client):
        payload = {"order_id": "ORD-TEST-003", "items": ["item-1"]}
        client.post("/orders", json=payload)
        response = client.get("/orders/ORD-TEST-003")
        data = response.json()
        assert data["order_id"] == "ORD-TEST-003"
        assert "created_at" in data


class TestMetrics:
    def test_metrics_endpoint_returns_prometheus_format(self, client):
        response = client.get("/metrics")
        assert response.status_code == 200
        assert "order_requests_total" in response.text or "text/plain" in response.headers.get("content-type", "")
