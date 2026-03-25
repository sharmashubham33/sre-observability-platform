# SLO Philosophy: Why We Alert on Burn Rate, Not Thresholds

## The Problem with Threshold Alerts

Most teams start with alerts like "error rate > 5% for 5 minutes." This creates two failure modes:

1. **Too sensitive:** A 30-second spike of errors from a retry storm triggers a page. The on-call engineer wakes up, checks the dashboard, sees the spike already resolved, and goes back to sleep. Repeat this 3 times a week and you have alert fatigue.

2. **Too slow:** A gradual degradation from 0.1% to 3% error rate over 6 hours never crosses 5%, so no alert fires. Meanwhile, customers are experiencing failures and your error budget is being consumed.

## SLIs, SLOs, and Error Budgets

These three concepts form a system, not individual metrics:

**SLI (Service Level Indicator):** A measurement of user-visible behavior. Not "CPU usage" or "memory pressure" (those are causes, not symptoms). Good SLIs:
- Availability: "What percentage of requests succeeded?"
- Latency: "What percentage of requests completed within the threshold?"

**SLO (Service Level Objective):** A target for the SLI over a time window.
- "99.9% of API Gateway requests succeed over 30 days"
- This means we're allowed 0.1% failure = ~43 minutes of downtime per month

**Error Budget:** The inverse of the SLO. A 99.9% SLO gives you a 0.1% error budget. This budget is *spent* by outages and *earned back* by reliability. It's a concrete, trackable number that turns "how reliable should we be?" from a philosophical debate into a math problem.

## Burn Rate Alerting

Burn rate answers: "At the current error rate, how fast are we consuming our error budget?"

- **Burn rate = 1:** Budget consumed evenly over 30 days (normal)
- **Burn rate = 6:** Budget exhausted in 5 days (warning)
- **Burn rate = 14.4:** Budget exhausted in 2 hours (critical)

### Multi-Window Approach

We use two windows for each alert:

```
Critical alert fires when:
  5-minute burn rate > 14.4x   (catches sudden spikes)
  AND
  1-hour burn rate > 14.4x     (confirms it's sustained)
```

The short window catches the spike. The long window prevents false positives from momentary blips. Both conditions must be true simultaneously.

### The Math

For a 99.9% SLO (budget = 0.1% = 0.001):

```
Burn rate = (actual error rate) / (allowed error rate)
         = (actual error rate) / 0.001

If actual error rate = 1.44%:
  Burn rate = 0.0144 / 0.001 = 14.4x
  Budget exhaustion time = 30 days / 14.4 = ~2 hours
```

This is why 14.4x is our critical threshold. At that rate, the entire monthly budget burns in 2 hours.

## Why Different SLOs for Different Services

Not every service needs 99.9% availability:

| Service | SLO | Rationale |
|---|---|---|
| API Gateway | 99.9% | Every customer request flows through here. Downtime = no customers can use the product. |
| Order Service | 99.5% | Brief delays in order creation are acceptable. Users can retry. |
| Payment Service | 99.5% | Depends on external payment gateway which has its own availability. Setting a tighter SLO than our dependency is meaningless. |

Setting uniform SLOs is a common mistake. A batch processing service doesn't need the same reliability as a real-time API. Over-provisioning SLOs wastes engineering effort on reliability work that doesn't improve customer experience.

## Error Budget Policy in Practice

The error budget policy isn't theoretical. It directly affects sprint planning:

- **Budget healthy (>75%):** Ship features, take risks, experiment
- **Budget tight (<25%):** Feature freeze, all hands on reliability
- **Budget exhausted (0%):** Postmortem required, no deploys until fixed

This creates a feedback loop. Teams that ship buggy code burn their budget and lose the ability to ship more features. Teams that invest in reliability earn the budget to move fast. The incentive structure is self-correcting.
