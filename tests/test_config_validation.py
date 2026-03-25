"""Validate configuration files are well-formed.

These tests don't require Docker — they verify that all YAML/JSON configs
parse correctly and contain expected keys.
"""

import json
import os
import pytest
import yaml

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_yaml(path):
    with open(os.path.join(PROJECT_ROOT, path), "r") as f:
        return yaml.safe_load(f)


def load_json(path):
    with open(os.path.join(PROJECT_ROOT, path), "r") as f:
        return json.load(f)


class TestPrometheusConfig:
    def test_prometheus_yml_parses(self):
        config = load_yaml("prometheus/prometheus.yml")
        assert "scrape_configs" in config
        assert "rule_files" in config
        assert "alerting" in config

    def test_scrape_configs_cover_all_services(self):
        config = load_yaml("prometheus/prometheus.yml")
        job_names = [sc["job_name"] for sc in config["scrape_configs"]]
        assert "api-gateway" in job_names
        assert "order-service" in job_names
        assert "payment-service" in job_names
        assert "go-exporter" in job_names
        assert "python-exporter" in job_names

    def test_recording_rules_parse(self):
        config = load_yaml("prometheus/recording-rules.yml")
        assert "groups" in config
        group_names = [g["name"] for g in config["groups"]]
        assert "sli_recording_rules" in group_names

    def test_slo_burn_rate_alerts_parse(self):
        config = load_yaml("prometheus/alerts/slo-burn-rate.yml")
        assert "groups" in config
        rules = config["groups"][0]["rules"]
        alert_names = [r["alert"] for r in rules]
        assert "GatewayHighBurnRate" in alert_names
        assert "PaymentServiceHighBurnRate" in alert_names

    def test_infrastructure_alerts_parse(self):
        config = load_yaml("prometheus/alerts/infrastructure.yml")
        rules = config["groups"][0]["rules"]
        alert_names = [r["alert"] for r in rules]
        assert "ServiceDown" in alert_names
        assert "HighErrorRate" in alert_names


class TestAlertmanagerConfig:
    def test_alertmanager_yml_parses(self):
        config = load_yaml("alertmanager/alertmanager.yml")
        assert "route" in config
        assert "receivers" in config
        assert "inhibit_rules" in config

    def test_receivers_defined(self):
        config = load_yaml("alertmanager/alertmanager.yml")
        receiver_names = [r["name"] for r in config["receivers"]]
        assert "oncall" in receiver_names
        assert "team" in receiver_names


class TestLokiConfig:
    def test_loki_config_parses(self):
        config = load_yaml("loki/loki-config.yaml")
        assert "server" in config
        assert "schema_config" in config

    def test_loki_auth_disabled(self):
        config = load_yaml("loki/loki-config.yaml")
        assert config["auth_enabled"] is False


class TestTempoConfig:
    def test_tempo_config_parses(self):
        config = load_yaml("tempo/tempo-config.yaml")
        assert "server" in config
        assert "distributor" in config
        assert "storage" in config


class TestOtelConfig:
    def test_otel_collector_config_parses(self):
        config = load_yaml("otel/collector-config.yaml")
        assert "receivers" in config
        assert "processors" in config
        assert "exporters" in config
        assert "service" in config

    def test_otel_pipelines_defined(self):
        config = load_yaml("otel/collector-config.yaml")
        pipelines = config["service"]["pipelines"]
        assert "traces" in pipelines
        assert "metrics" in pipelines
        assert "logs" in pipelines


class TestGrafanaConfig:
    def test_datasources_parse(self):
        config = load_yaml("grafana/provisioning/datasources.yaml")
        assert "datasources" in config
        names = [ds["name"] for ds in config["datasources"]]
        assert "Prometheus" in names
        assert "Loki" in names
        assert "Tempo" in names

    def test_dashboards_provisioning_parses(self):
        config = load_yaml("grafana/provisioning/dashboards.yaml")
        assert "providers" in config

    def test_slo_dashboard_valid_json(self):
        dashboard = load_json("grafana/dashboards/slo-error-budget.json")
        assert "dashboard" in dashboard
        assert "panels" in dashboard["dashboard"]

    def test_golden_signals_dashboard_valid_json(self):
        dashboard = load_json("grafana/dashboards/golden-signals.json")
        assert "dashboard" in dashboard

    def test_service_map_dashboard_valid_json(self):
        dashboard = load_json("grafana/dashboards/service-map.json")
        assert "dashboard" in dashboard

    def test_log_correlation_dashboard_valid_json(self):
        dashboard = load_json("grafana/dashboards/log-correlation.json")
        assert "dashboard" in dashboard


class TestSLODefinitions:
    def test_slo_definitions_parse(self):
        config = load_yaml("slo/definitions.yaml")
        assert "services" in config
        assert "api-gateway" in config["services"]
        assert "order-service" in config["services"]
        assert "payment-service" in config["services"]

    def test_each_service_has_availability_and_latency_slo(self):
        config = load_yaml("slo/definitions.yaml")
        for service_name, service in config["services"].items():
            assert "slos" in service, f"{service_name} missing slos"
            assert "availability" in service["slos"], f"{service_name} missing availability SLO"
            assert "latency" in service["slos"], f"{service_name} missing latency SLO"
            assert 0 < service["slos"]["availability"]["target"] <= 1
            assert 0 < service["slos"]["latency"]["target"] <= 1


class TestDockerCompose:
    def test_docker_compose_parses(self):
        config = load_yaml("docker-compose.yml")
        assert "services" in config
        expected_services = [
            "api-gateway", "order-service", "payment-service",
            "go-exporter", "python-exporter",
            "prometheus", "alertmanager", "loki", "tempo",
            "otel-collector", "grafana",
        ]
        for svc in expected_services:
            assert svc in config["services"], f"Missing service: {svc}"


class TestNoHardcodedSecrets:
    """Ensure no API keys, passwords, or tokens are hardcoded."""

    def test_no_secrets_in_env_example(self):
        with open(os.path.join(PROJECT_ROOT, ".env.example"), "r") as f:
            content = f.read()
        secret_patterns = ["sk-", "pk-", "password=", "token=", "secret="]
        for pattern in secret_patterns:
            assert pattern not in content.lower(), f"Possible secret found: {pattern}"
