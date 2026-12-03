# Identity Core test preparation

This fixture checkpoint for Issue #35 uses the existing disposable PostgreSQL engine and manual UTC clock. It adds no identity schema, runtime or authorization behavior. The [P-ID v0.4 contract](../../docs/contracts/P-ID.md) and its [26-case test plan](../../docs/contracts/P-ID-test-plan.md) remain the source of requirements.

After `make bootstrap`, run the isolated fixture checks:

```sh
uv run --no-sync pytest tests/identity
PARALLEL_PG_BIN=/usr/lib/postgresql/16/bin uv run --no-sync pytest tests/backend/test_identity_transaction_support.py
```

Select the installed PostgreSQL binaries with `PARALLEL_PG_BIN` or `PATH`. These tests use the existing Unix-socket-only cluster and a fresh database per case. No migration or external service is needed. The unchanged Engineering workflow collects both directories in their respective Python steps.

Use independent holder, contender and observer connections in a disposable database. The holder acquires the relevant lock and the helper waits until `pg_blocking_pids` reports that it blocks the contender. Advance `identity_clock` only after that observation, then commit or roll back the holder. Place `identity_checkpoint` hooks in future test doubles where an application decision or response must pause. The SQL observation, rather than a timed delay, establishes lock order. Observe committed effects from a separate connection.

| Future scenario | Prepared fixture evidence | Product assertions still unrun |
|---|---|---|
| ID-T1.6 · Account uniqueness and rollback | A contender waits for a transaction and proceeds after either commit or rollback. | One account per realm/subject. Rollback leaves no account, consumed proof or session. |
| ID-T3.1/T3.2/T3.4 · Session and approval timing | The manual UTC clock moves by one explicit tick while the contender waits, without using the request's clock. | Verify exact idle, absolute and approval deadlines. Immediately reject the old token after successful rotation. The successor keeps the original absolute deadline. Sensitive responses disclose only after commit. |
| ID-T5.1/T5.2 · Revocation and expiry under contention | Independent connections verify the expected blocker, and an unrelated transaction never gets classified as a blocker. | Run both commit orders for revocation or block against an authorized action. Recheck authority and time after lock acquisition. Confirm denied and rolled-back actions leave no committed effects. |

The fixture assertions use only advisory locks and synthetic time. They do not count as passes for any of the 26 product scenarios.

## Transaction failure fixtures for the I1 audit

Run the nine cases with the existing disposable PostgreSQL harness.

```sh
PARALLEL_PG_BIN=/usr/lib/postgresql/16/bin uv run --no-sync pytest -v tests/backend/test_identity_transaction_failures.py
```

The backend suite collects this file in the existing Engineering job. It imports
`identity_clock` and `identity_checkpoint` explicitly from the sibling Identity
suite. Four cases observe actual PostgreSQL primary-key, unique, foreign-key and
row waits after a transaction has already staged a write. The worker reaches the
exact deadline while waiting, then completes the SQL after the holder rolls back.
The final clock check rolls back the worker's writes. A fifth case cancels an
observed row wait, checks SQLSTATE `57014`, rolls back, invalidates the connection
and verifies that a fresh checkout can write the same staged key.

Four cases compare a cancellation before commit, an acknowledged commit and
two lost-acknowledgment simulations with opposite durable database outcomes.
The fixture controls the actual local commit or rollback and hides its result
from the caller in both loss cases. An independent connection verifies
visibility. There is no simulated provider, product authorization, network
fault injection or measurement of transaction budgets.
