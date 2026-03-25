"""Shared test fixtures and configuration."""

import sys
import os

# Add project root to path so tests can import sample apps
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

# Add each sample app to path for direct import
sys.path.insert(0, os.path.join(PROJECT_ROOT, "sample-app", "api-gateway"))
sys.path.insert(0, os.path.join(PROJECT_ROOT, "sample-app", "order-service"))
sys.path.insert(0, os.path.join(PROJECT_ROOT, "sample-app", "payment-service"))

# Create importable package aliases
# This allows tests to import from sample_app_order.main, etc.
import importlib
import types

for name, path in [
    ("sample_app_order", os.path.join(PROJECT_ROOT, "sample-app", "order-service")),
    ("sample_app_payment", os.path.join(PROJECT_ROOT, "sample-app", "payment-service")),
    ("sample_app_gateway", os.path.join(PROJECT_ROOT, "sample-app", "api-gateway")),
]:
    pkg = types.ModuleType(name)
    pkg.__path__ = [path]
    sys.modules[name] = pkg
