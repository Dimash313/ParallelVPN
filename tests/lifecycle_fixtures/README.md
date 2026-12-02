# Synthetic lifecycle reference model

This standalone suite exercises selected [P-LIFE v0.3](../../docs/contracts/P-LIFE.md)
outcomes for Issue #65. Fixed UTC instants, integer byte limits and device
counts are fixtures. The model evaluates an already established predecessor
and at most one acquired successor per example. It takes the trusted time,
authorization result, device-capability evidence and verified usage as inputs.
There is no database, network, provider adapter, payment or account data.

Run from the repository root after installing the locked development tools.

```sh
uv run --no-sync pytest -q tests/lifecycle_fixtures/scenarios.py
```

| Model scenarios | Contract points |
| --- | --- |
| Half-open UTC windows, one booked successor, delayed activation, no overlap | LIFE-01/02 and LIFE-T1.2–T1.4/T1.7 |
| Own quota per term, no balance carryover, unknown baseline, exact byte and freshness edges | LIFE-02 and LIFE-T1.5/T3.1–T3.6 |
| Hold before booking, booked cutover during a hold, independent release and access checks | LIFE-02/04 and LIFE-T1.6/T2.3 |
| Lower slot cap at cutover, verified registrations and reservations, rejection of unknown or excess capacity | LIFE-03 and LIFE-T4.4–T4.6 |
| Blocked account, missing authority and terminal revocation despite late verification | LIFE-01/03/04 and LIFE-T2.3 |

An injected final authority result stands in for the shared serialization
boundary. The suite does not simulate persistence, lock races, provider
enforcement, device withdrawal or trial eligibility. Usage input is a
previously verified snapshot, with timing and period membership checked by
the model. The verifier's clock decides cutover. Unverified report timestamps
and commerce events are outside the model. Known stale usage can preserve
exhaustion, while unusable evidence cannot authorize new access.

The required **Engineering checks** job runs the command above as a
dedicated step for all 35 model cases. Default pytest collection and the
PostgreSQL suites remain separate. Repository lint and type checks include
the model and scenarios.

These assertions exercise the model only. The [30 product acceptance cases](../../docs/contracts/P-LIFE-test-plan.md)
remain unrun. P-ID, P-LIFE, P-PAY and P-DATA versioned acceptance and
authorized agreement on the common transaction boundary remain open.
