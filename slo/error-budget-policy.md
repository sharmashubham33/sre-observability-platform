# Error Budget Policy

This policy defines what happens as error budget is consumed. It balances feature velocity against reliability.

## Budget Thresholds

| Budget Remaining | State | Actions |
|---|---|---|
| 100% - 75% | **Healthy** | Normal development velocity. Feature releases proceed as planned. |
| 75% - 50% | **Caution** | Team reviews recent deployments for regression. Increase monitoring of new releases. |
| 50% - 25% | **At Risk** | Halt non-critical feature releases. Focus engineering effort on reliability improvements. Post-incident reviews required for every error spike. |
| 25% - 0% | **Budget Exhausted** | Feature freeze. All engineering effort redirected to reliability. Only emergency fixes and reliability improvements are deployed. |

## Escalation Path

1. **Automated alerts** fire at each threshold (see `prometheus/alerts/slo-burn-rate.yml`)
2. **On-call engineer** triages and determines if the burn is from a deployment, infrastructure issue, or dependency
3. **SRE team lead** is notified when budget drops below 50%
4. **Engineering manager** is notified when budget drops below 25% to authorize feature freeze

## Monthly Review

On the first Monday of each month:
- Review each service's error budget consumption
- Identify top contributors to budget burn
- Decide whether to adjust SLO targets based on business requirements
- Plan reliability improvements for services that consistently burn budget

## Exceptions

Emergency deploys (security patches, data loss prevention) bypass the feature freeze, but require:
- Written justification
- Canary deployment
- Immediate rollback plan
- Post-deploy monitoring for 1 hour minimum
