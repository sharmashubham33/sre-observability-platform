# Incident Simulation: Payment Service Degradation

This document walks through a realistic incident using the observability platform, exactly as you would in a real on-call situation.

## The Scenario

It's Tuesday at 2 PM. You get a page: "PaymentServiceHighBurnRate — burning error budget 14.4x faster than allowed."

## Step 1: Acknowledge and Assess

Open the SLO Error Budget Dashboard: http://localhost:3000/d/slo-error-budget

What you see:
- Payment Service availability gauge is at 94.5% (target: 99.5%)
- Error budget is dropping rapidly
- Burn rate is at 16x

First question: Is this affecting customers? Check the API Gateway gauge. If it's also degraded, yes, the impact is user-facing.

## Step 2: Identify the Symptom

Switch to Golden Signals dashboard: http://localhost:3000/d/golden-signals

Look at the four signals:
- **Rate:** Request rate is normal (this isn't a traffic spike)
- **Errors:** Payment service error rate jumped from 5% to 35%
- **Duration:** Payment P99 is still normal (this isn't a latency issue)
- **Saturation:** DB pool and queue depths are normal

Conclusion: This is an error rate issue, not a latency or saturation issue. Something is causing payment processing to fail.

## Step 3: Check Logs

Switch to Logs + Traces Correlation: http://localhost:3000/d/log-correlation

Filter: `{compose_service="payment-service"} |= "ERROR"`

You see logs like:
```json
{"time":"...","service":"payment-service","level":"ERROR","message":"Payment failed for order ORD-45231: gateway_timeout"}
```

The error type is `gateway_timeout`. This points to the external payment gateway being unreachable or slow.

## Step 4: Check Traces for Detail

Click on a trace ID from the error log. In Tempo, you see:

```
api-gateway (120ms)
  └── order-service (45ms)  ✓
  └── payment-service (5002ms)  ✗ gateway_timeout
```

The payment service span shows it waited 5 seconds before timing out. The order service is fine. This confirms the payment gateway dependency is the root cause.

## Step 5: Check External Dependencies

Look at the infrastructure exporter metrics:

```
infra_dependency_up{dependency="stripe_api"} = 0
infra_dependency_latency_seconds{dependency="stripe_api"} = 4.8
```

The payment gateway is either down or extremely slow.

## Step 6: Mitigate

Options:
1. **Circuit breaker:** If we had one, it would have tripped already, returning fast failures instead of 5-second timeouts
2. **Fallback:** Queue payments for retry when the gateway recovers
3. **Communication:** Update the status page, notify customer support

For this demo, we restore the service:

```bash
make chaos-restore
```

## Step 7: Postmortem Data

After the incident, the observability platform provides:
- **Exact start time:** From the burn rate alert firing time
- **Duration:** From alert fire to resolution
- **Customer impact:** Error budget consumed (visible on SLO dashboard)
- **Root cause evidence:** Traces showing gateway_timeout, dependency_up metric
- **Blast radius:** Only payment processing affected; order creation was healthy

This data writes itself into a postmortem. No guessing, no "I think it started around 2 PM."

## Key Interview Points

When explaining this to an interviewer:

1. "I started from the SLO dashboard, not from individual service metrics. This tells me immediately whether customers are affected and how much budget we've burned."

2. "I used the golden signals to narrow down the problem type. Rate was normal, so it's not a traffic issue. Latency was normal for successful requests. It was purely an error rate spike."

3. "I correlated logs to traces to pinpoint the exact failure. The trace showed the payment service waiting 5 seconds before timing out, and the log showed it was a gateway_timeout from the external payment provider."

4. "The observability platform gave me everything I needed for the postmortem without any manual data collection."
