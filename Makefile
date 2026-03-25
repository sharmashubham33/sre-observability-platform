.PHONY: up down restart build logs health test load load-spike load-degrade chaos-kill chaos-latency chaos-restore clean

# ============================================================
# Core commands
# ============================================================

up: ## Start the full observability stack
	docker compose up -d --build
	@echo ""
	@echo "Stack is starting..."
	@echo "  Grafana:      http://localhost:3000  (admin/admin)"
	@echo "  Prometheus:   http://localhost:9090"
	@echo "  Alertmanager: http://localhost:9093"
	@echo "  API Gateway:  http://localhost:8000"
	@echo ""
	@echo "Run 'make load' to start generating traffic"

down: ## Stop everything
	docker compose down

restart: ## Restart all services
	docker compose restart

build: ## Rebuild all containers
	docker compose build --no-cache

logs: ## Tail logs from all services
	docker compose logs -f

logs-%: ## Tail logs from a specific service (e.g., make logs-payment-service)
	docker compose logs -f $*

# ============================================================
# Health checks
# ============================================================

health: ## Check health of all services
	@echo "API Gateway:"; curl -sf http://localhost:8000/health | python -m json.tool 2>/dev/null || echo "  DOWN"
	@echo "Order Service:"; curl -sf http://localhost:8001/health | python -m json.tool 2>/dev/null || echo "  DOWN"
	@echo "Payment Service:"; curl -sf http://localhost:8002/health | python -m json.tool 2>/dev/null || echo "  DOWN"
	@echo "Prometheus:"; curl -sf http://localhost:9090/-/healthy && echo "  UP" || echo "  DOWN"
	@echo "Grafana:"; curl -sf http://localhost:3000/api/health | python -m json.tool 2>/dev/null || echo "  DOWN"

# ============================================================
# Load generation
# ============================================================

load: ## Generate normal traffic (10 req/s)
	pip install -q requests && python loadgen/loadgen.py --scenario normal --rps 10

load-spike: ## Generate traffic with spike scenario
	pip install -q requests && python loadgen/loadgen.py --scenario spike --rps 5

load-degrade: ## Generate gradually degrading traffic
	pip install -q requests && python loadgen/loadgen.py --scenario degradation --rps 10

# ============================================================
# Chaos engineering
# ============================================================

chaos-kill: ## Kill payment-service (usage: make chaos-kill or SERVICE=order-service make chaos-kill)
	bash chaos/kill-service.sh $(or $(SERVICE),payment-service)

chaos-latency: ## Inject latency (usage: make chaos-latency or SERVICE=order-service LATENCY=5000 make chaos-latency)
	bash chaos/inject-latency.sh $(or $(SERVICE),payment-service) $(or $(LATENCY),3000)

chaos-restore: ## Restore all services to normal
	bash chaos/kill-service.sh --restore

# ============================================================
# Demo workflow
# ============================================================

demo: up ## Full demo: start stack, wait for ready, generate traffic
	@echo "Waiting 30s for services to initialize..."
	@sleep 30
	@echo "Starting normal load generation..."
	@echo "Open Grafana at http://localhost:3000 to watch dashboards"
	pip install -q requests && python loadgen/loadgen.py --scenario normal --rps 10

# ============================================================
# Testing
# ============================================================

test: ## Run all tests
	python -m pytest tests/ -v

# ============================================================
# Cleanup
# ============================================================

clean: ## Stop everything and remove volumes
	docker compose down -v
	@echo "All containers and volumes removed"

# ============================================================
# Help
# ============================================================

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-15s\033[0m %s\n", $$1, $$2}'

.DEFAULT_GOAL := help
