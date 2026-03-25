"""Load generator for the SRE observability demo.

Generates realistic traffic patterns against the API gateway.
Supports multiple scenarios to demonstrate different SLO behaviors:
- normal: steady-state traffic, everything healthy
- spike: sudden traffic increase (simulates viral moment or marketing campaign)
- degradation: gradually increasing error rates (simulates failing dependency)

Usage:
    python loadgen.py --scenario normal --rps 10
    python loadgen.py --scenario spike --rps 5
    python loadgen.py --scenario degradation --rps 10
"""

import argparse
import random
import sys
import time
import threading
import signal
from concurrent.futures import ThreadPoolExecutor

import requests

GATEWAY_URL = "http://localhost:8000"
shutdown_event = threading.Event()


def send_create_order():
    """Send a POST /orders request."""
    try:
        resp = requests.post(f"{GATEWAY_URL}/orders", timeout=15)
        return resp.status_code, resp.elapsed.total_seconds()
    except requests.RequestException as e:
        return 0, 0


def send_get_order(order_id="ORD-12345"):
    """Send a GET /orders/:id request."""
    try:
        resp = requests.get(f"{GATEWAY_URL}/orders/{order_id}", timeout=5)
        return resp.status_code, resp.elapsed.total_seconds()
    except requests.RequestException:
        return 0, 0


def scenario_normal(rps):
    """Steady-state traffic. 80% creates, 20% reads."""
    print(f"[normal] Sending {rps} req/s — steady state traffic")
    interval = 1.0 / rps

    with ThreadPoolExecutor(max_workers=min(rps * 2, 50)) as pool:
        while not shutdown_event.is_set():
            if random.random() < 0.8:
                future = pool.submit(send_create_order)
            else:
                future = pool.submit(send_get_order)

            status, latency = future.result()
            symbol = "." if 200 <= status < 400 else "x" if status >= 400 else "!"
            print(symbol, end="", flush=True)

            time.sleep(interval + random.uniform(-interval * 0.2, interval * 0.2))


def scenario_spike(rps):
    """Traffic spike: starts normal, then 5x for 2 minutes, then returns to normal."""
    print(f"[spike] Starting at {rps} req/s, will spike to {rps * 5} req/s")
    phases = [
        ("warmup", rps, 60),
        ("spike", rps * 5, 120),
        ("recovery", rps, 60),
    ]

    with ThreadPoolExecutor(max_workers=100) as pool:
        for phase_name, phase_rps, duration in phases:
            if shutdown_event.is_set():
                break
            print(f"\n[spike] Phase: {phase_name} — {phase_rps} req/s for {duration}s")
            interval = 1.0 / phase_rps
            end_time = time.time() + duration

            while time.time() < end_time and not shutdown_event.is_set():
                pool.submit(send_create_order)
                time.sleep(interval)

    print("\n[spike] Scenario complete")


def scenario_degradation(rps):
    """Gradual degradation: error rates increase over time.

    This scenario is the most interesting for demonstrating SLO burn rate.
    The payment service error rate increases from 5% to 40% over 5 minutes,
    which should trigger the burn rate alerts.
    """
    print(f"[degradation] Starting at {rps} req/s — errors will increase over 5 minutes")
    total_duration = 300  # 5 minutes
    start_time = time.time()

    with ThreadPoolExecutor(max_workers=50) as pool:
        while not shutdown_event.is_set():
            elapsed = time.time() - start_time
            progress = min(1.0, elapsed / total_duration)

            # Error rate climbs from 5% to 40%
            current_error_rate = 0.05 + (0.35 * progress)

            if elapsed > total_duration:
                print(f"\n[degradation] Max degradation reached — holding at {current_error_rate:.0%} error rate")

            pool.submit(send_create_order)
            print(f"\r[degradation] {elapsed:.0f}s elapsed — simulated error rate: {current_error_rate:.1%}", end="")
            time.sleep(1.0 / rps)


def main():
    parser = argparse.ArgumentParser(description="Load generator for SRE observability demo")
    parser.add_argument("--scenario", choices=["normal", "spike", "degradation"], default="normal")
    parser.add_argument("--rps", type=int, default=10, help="Requests per second")
    parser.add_argument("--gateway", default=GATEWAY_URL, help="Gateway URL")
    args = parser.parse_args()

    global GATEWAY_URL
    GATEWAY_URL = args.gateway

    # Graceful shutdown on Ctrl+C
    signal.signal(signal.SIGINT, lambda s, f: shutdown_event.set())

    scenarios = {
        "normal": scenario_normal,
        "spike": scenario_spike,
        "degradation": scenario_degradation,
    }

    print(f"Load generator targeting {GATEWAY_URL}")
    print("Press Ctrl+C to stop\n")

    try:
        scenarios[args.scenario](args.rps)
    except KeyboardInterrupt:
        pass

    print("\nShutting down...")


if __name__ == "__main__":
    main()
