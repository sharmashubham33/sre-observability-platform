# SLO Calculation Reference

## Availability SLI

```
availability = successful_requests / total_requests

where:
  successful_requests = requests with status != 5xx
  total_requests = all requests
```

Prometheus query:
```promql
sum(rate(gateway_requests_total{status!~"5.."}[5m]))
/
sum(rate(gateway_requests_total[5m]))
```

## Latency SLI

```
latency_sli = requests_within_threshold / total_requests

where:
  requests_within_threshold = requests completing in < threshold_ms
  total_requests = all requests
```

Prometheus query (using histogram bucket):
```promql
sum(rate(gateway_request_duration_seconds_bucket{le="0.5"}[5m]))
/
sum(rate(gateway_request_duration_seconds_count[5m]))
```

## Error Budget

```
error_budget = 1 - SLO_target

For 99.9% SLO:
  error_budget = 1 - 0.999 = 0.001 (0.1%)

Monthly budget in minutes:
  30 days * 24 hours * 60 minutes * 0.001 = 43.2 minutes
```

## Burn Rate

```
burn_rate = actual_error_rate / allowed_error_rate

Example:
  actual_error_rate = 0.5% = 0.005
  allowed_error_rate = 0.1% = 0.001
  burn_rate = 0.005 / 0.001 = 5x
```

## Time to Budget Exhaustion

```
hours_remaining = (30 days * 24 hours) / burn_rate

At 14.4x burn rate:
  720 / 14.4 = 50 hours... wait, that's not 2 hours.

Correction - the burn rate in alerting context:
  At 14.4x, the error rate is consuming budget 14.4x faster than the
  sustainable rate. Over a 30-day window, this means:

  Time to exhaust = SLO_window / burn_rate = 30 days / 14.4 = 2.08 days

  But we calculate burn rate over short windows (5m, 1h), not 30 days.
  The alert says: "IF current error rate is sustained, budget exhausts in ~2 days"

  For a 2-hour exhaustion alert:
  burn_rate = 30 * 24 / 2 = 360x

  The Google SRE Workbook uses these thresholds:
  - 14.4x burn = exhausts in ~2 days (with 2% budget in 2 hours)
  - 6x burn = exhausts in ~5 days
  - 1x burn = exactly on track for 30-day window
```

## Alert Threshold Reference

| Severity | Burn Rate | Short Window | Long Window | Budget Consumed |
|---|---|---|---|---|
| Critical (page) | 14.4x | 5m | 1h | 2% in 1 hour |
| Warning (ticket) | 6x | 30m | 6h | 5% in 6 hours |
| Info (dashboard) | 3x | 6h | 3d | 10% in 3 days |
