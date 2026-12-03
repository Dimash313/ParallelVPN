# Synthetic lifecycle reference model

This standalone suite exercises selected [P-LIFE v0.3](../../docs/contracts/P-LIFE.md)
outcomes for Issues #65 and #82. Fixed UTC instants, integer byte limits and device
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
| Own quota per term, no balance carryover, unknown baseline, exact byte and freshness edges | LIFE-02 and LIFE-T1.5/T3.1/T3.2/T3.4/T3.5 |
| Hold before booking, booked cutover during a hold, independent release and access checks | LIFE-02/04 and LIFE-T1.6/T2.3 |
| Lower slot cap at cutover, verified registrations and reservations, rejection of unknown or excess capacity | LIFE-03 and LIFE-T4.4–T4.6 |
| Blocked account, missing authority and terminal revocation despite late verification | LIFE-01/03/04 and LIFE-T2.3 |

The 16 history regressions from Issue #82 cover these parts of the matrix.

| Scenario | Cases | Contract points and assertions |
| --- | ---: | --- |
| Outage and replay | 3 | LIFE-01/02, LIFE-T3.1/T3.6. Missing evidence preserves exhaustion. Replays keep the original freshness at each side of the age boundary and cannot reopen access. |
| Unusable observation | 9 | LIFE-02, LIFE-T3.1/T3.3. Earlier, conflicting or lower counts, foreign periods, excessive skew and invalid bytes leave accepted history intact and deny admission. |
| Recovery with fresh verified usage | 1 | LIFE-02, LIFE-T3.2/T3.3/T3.6. Missing, stale and contradictory evidence denies admission below the limit. A fresh verified increase permits eligible admissions. |
| Predecessor and successor history | 2 | LIFE-02, LIFE-T1.2–T1.4/T3.2/T3.4. At scheduled or delayed activation, the new period needs its own baseline. Late predecessor evidence and observations before the new start are rejected. Each period can exhaust independently. |
| State precedence with retained exhaustion | 1 | LIFE-01/02, LIFE-T1.6. Hold and release preserve exhaustion. Expiry and terminal revocation take precedence. |

`record_usage` returns an immutable grant snapshot holding the latest accepted
observation for each period, with at most two entries in this fixture. Callers
pass that snapshot to subsequent checks at advancing fixture UTC instants.
`check` requires an explicit current-period observation for numeric remaining
quota and for admission. Missing or rejected evidence yields `unknown` and
`None` for remaining quota, even when retained evidence proves exhaustion. An
exact replay keeps its original observation time. The history compares the
timestamps and counts of already verified synthetic inputs. Earlier samples,
same-time count conflicts and lower counts are rejected for reconciliation.
Unsupported or unverified evidence is represented as missing input.

Provider binding and observation identity/order verification, correction
authorization and durable reconciliation remain open. The suite assumes a
verified clock and an injected final authority result. Persistence, lock races,
actual provider enforcement, device withdrawal and trial eligibility are outside
the fixture scope.

The required **Engineering checks** job runs the command above as a
dedicated step for all 51 model cases (35 existing and 16 added). Default
pytest collection and the PostgreSQL suites run in other steps. Repository
lint and type checks include the model and scenarios.

These assertions exercise the model only. The [30 product acceptance cases](../../docs/contracts/P-LIFE-test-plan.md)
remain unrun. P-ID, P-LIFE, P-PAY and P-DATA versioned acceptance and
authorized agreement on the common transaction boundary remain open.
