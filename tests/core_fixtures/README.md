# Disposable Core transaction fixtures

These tests use the shared PostgreSQL harness. It starts a private cluster with TCP disabled, clears inherited libpq settings, and connects over a private Unix socket. Each case gets a fresh database with two synthetic tables created inside that database. PostgreSQL binaries must be on `PATH` or supplied using `PARALLEL_PG_BIN`.

Run from the repository root after `make bootstrap`.

```sh
PARALLEL_PG_BIN=/usr/lib/postgresql/16/bin uv run --no-sync pytest -v tests/core_fixtures/transactions.py
```

The required **Engineering checks** job runs this command in a dedicated step using the runner's PostgreSQL 16 installation. The log lists all ten case results. A nonzero pytest exit, including a test failure, PostgreSQL setup error or an empty collection, fails the job. The default Python suite and the existing `tests/backend` step retain their own test collection. The normal lint and type checks include the fixture source.

| Fixture invariant | Cases and assertions |
|---|---|
| Atomic rollback | Fail after the receipt write and after both writes. A separate connection sees only the previously committed reservation before and after rollback. A retry commits the intended records once. |
| Single reservation | PostgreSQL reports the contender waiting on the first insert. Cover first transaction commit and rollback. Exactly one claimant persists in either case. |
| Stable order and clock | Pass lock keys in reverse order across four classes, including two keys in one class. An observer probes later keys while PostgreSQL reports the worker blocked on the first. Advance the shared test clock during the wait. Verify acquisition order and receipt persistence just before, exactly at and after the deadline. |
| Replay | Reuse a fixture request key with the same and changed fingerprints. Assert recorded replay or conflict and verify the original receipt and reservation. |
| Pending ambiguity | An inconclusive synthetic observation preserves the pending reservation through replay and an attempted competing claim. A later definitive fixture observation confirms only the original reservation. |

The ten cases exercise fixture-level database invariants and bounded contention. They cover zero of the [26 P-ID](../../docs/contracts/P-ID-test-plan.md), [30 P-LIFE](../../docs/contracts/P-LIFE-test-plan.md) and [24 P-PAY](../../docs/contracts/P-PAY-test-plan.md) acceptance scenarios. Versioned contract acceptance and authorized sign-off on the shared transaction boundary remain prerequisites for affected implementation. Product lock ordering and deadlock behavior require evidence from the eventual server paths. [Issue #58](https://github.com/Dimash313/ParallelVPN/issues/58) · [Issue #35](https://github.com/Dimash313/ParallelVPN/issues/35)
