# Synthetic PostgreSQL migrations

`0001_synthetic_probe` creates an integer-only probe table with a primary key and a nonnegative-value constraint. Alembic records its revision in PostgreSQL and downgrades by dropping the throwaway table. The API and worker do not load Alembic or connect to a database. Product tables, migration orchestration and deployment configuration require later reviewed work. The migration environment takes a SQLAlchemy connection from the harness and has no DSN or standalone deploy command.

Run as an unprivileged user on Linux with PostgreSQL server binaries and system `libpq` from the OS package manager. The CI baseline is PostgreSQL 16 from the Ubuntu 24.04 hosted runner. Debian PostgreSQL 17 is also usable. Run from the repository root and use the actual installation directory when it differs from the example.

```sh
uv sync --locked --all-packages
PARALLEL_PG_BIN=/usr/lib/postgresql/16/bin make test-postgres
```

`PARALLEL_PG_BIN` selects binaries. If unset, the harness searches `PATH`. The selected suite fails if it cannot start PostgreSQL or run the migrations. Normal `make check` selects the offline Python tests; `Engineering checks` also runs the PostgreSQL suite as a required step.

The harness creates a fresh cluster in a private `0700` directory at `/tmp/pvpg-*`, disables TCP, clears inherited `PG*` settings and uses a private Unix socket with no password. It initializes with a synthetic role and allocates one disposable `probe_*` database per test. Tests use synthetic fixtures only.

Alembic requires a caller-owned transaction and an explicit cluster path. The path must be an owned private directory containing the disposable marker. The migration checks the connected Psycopg driver's effective socket, database and user before querying PostgreSQL. The server must confirm the same random cluster identity, data directory, socket settings, database and role. Missing or mismatched evidence rejects both upgrade and downgrade before DDL. This guard targets accidental misuse of the synthetic entry point. It is not a security boundary against code running as the same OS user.

The harness owns the foreground postmaster and uses bounded readiness and shutdown waits. Cleanup disposes connections and drops per-test databases. It removes the cluster directory only after the process has exited and the postmaster PID file and socket are gone. A shutdown failure preserves the data directory and log and reports the path. A forced termination can also interrupt teardown. Inspect the retained directory and use the matching `pg_ctl` with that directory's `data` path to verify or stop the server before removal.

| Evidence | Assertion |
|---|---|
| PG-T0 · Isolation | The server listens on no TCP addresses and the test connection is a Unix socket. |
| PG-T1 · Migration lifecycle | Fresh upgrade, repeat upgrade preserves rows, downgrade clears revision and table, re-upgrade starts empty. |
| PG-T2 · Transactional DDL | Constraint failure in the same transaction rolls back both probe DDL and Alembic revision metadata. |
| PG-T3 · Transactional writes | A second failed write rolls back the first. A separate connection observes only committed rows. |
| PG-T4 · Concurrent writes | Two transactions competing for one key yield one commit and one unique-constraint rejection. |
| BE-01 · Migration guard | Reject missing context, non-PostgreSQL or non-probe targets, mismatched socket or cluster marker, missing transaction and autocommit. |
| BE-02 · Cleanup | Simulated readiness timeout stops the owned child before removal. Shutdown timeout or leftover process markers preserve the cluster and log. |
| BE-03 · Local command | `make test-postgres` runs the same explicit suite invoked by the required CI step. |

Alembic and SQLAlchemy (MIT) and the pure Python Psycopg driver (LGPL-3.0-only) are development dependencies locked in `uv.lock`, with transitives and provenance in `DEPENDENCIES.json`. Psycopg uses the system `libpq` from PostgreSQL (PostgreSQL License) without bundling another client library. Respect notices and applicable license obligations if redistributing these dependencies. The server and libpq are OS components outside the Python lock. CI reports the installed server version. [PostgreSQL license and source](https://www.postgresql.org/about/licence/) · [Ubuntu 24.04 runner manifest](https://github.com/actions/runner-images/blob/main/images/ubuntu/Ubuntu2404-Readme.md)

The PostgreSQL results establish only the synthetic behavior above. The contract test cases in `docs/contracts/` apply when the corresponding approved product behavior exists.
