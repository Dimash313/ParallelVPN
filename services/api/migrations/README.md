# Synthetic PostgreSQL migrations

`0001_synthetic_probe` creates an integer-only probe table with a primary key and a nonnegative-value constraint. Alembic records its revision in PostgreSQL and downgrades by dropping the throwaway table. The API and worker do not load Alembic or connect to a database. Product tables, migration orchestration and deployment configuration require later reviewed work. The migration environment takes a SQLAlchemy connection from the harness and has no DSN or standalone deploy command.

Run as an unprivileged user on Linux with PostgreSQL server binaries and system `libpq` from the OS package manager. The CI baseline is PostgreSQL 16 from the Ubuntu 24.04 hosted runner. Debian PostgreSQL 17 is also usable. Run from the repository root and use the actual installation directory when it differs from the example.

```sh
uv sync --locked --all-packages
PARALLEL_PG_BIN=/usr/lib/postgresql/16/bin uv run --no-sync pytest tests/backend
```

`PARALLEL_PG_BIN` selects binaries. If unset, the harness searches `PATH`. The selected suite fails if it cannot start PostgreSQL or run the migrations. Normal `make check` selects the offline Python tests; `Engineering checks` also runs the PostgreSQL suite as a required step.

The harness creates a fresh cluster in a private `0700` directory at `/tmp/pvpg-*`, disables TCP, ignores inherited `PG*` settings and uses a private Unix socket with no password. It initializes with a synthetic role and allocates one disposable database per test. Tests contain only integer fixtures. Cleanup disposes connections, drops the databases, stops the cluster and removes the temporary directory. The path is short to stay within Unix socket limits. A forced termination of the test process can interrupt teardown. Inspect the temporary cluster and stop it with the matching `pg_ctl` before removing its directory if that occurs.

| Evidence | Assertion |
|---|---|
| PG-T0 · Isolation | The server listens on no TCP addresses and the test connection is a Unix socket. |
| PG-T1 · Migration lifecycle | Fresh upgrade, repeat upgrade preserves rows, downgrade clears revision and table, re-upgrade starts empty. |
| PG-T2 · Transactional DDL | Constraint failure in the same transaction rolls back both probe DDL and Alembic revision metadata. |
| PG-T3 · Transactional writes | A second failed write rolls back the first. A separate connection observes only committed rows. |
| PG-T4 · Concurrent writes | Two transactions competing for one key yield one commit and one unique-constraint rejection. |

Alembic and SQLAlchemy (MIT) and the pure Python Psycopg driver (LGPL-3.0-only) are development dependencies locked in `uv.lock`, with transitives and provenance in `DEPENDENCIES.json`. Psycopg uses the system `libpq` from PostgreSQL (PostgreSQL License) without bundling another client library. Respect notices and applicable license obligations if redistributing these dependencies. The server and libpq are OS components outside the Python lock. CI reports the installed server version. [PostgreSQL license and source](https://www.postgresql.org/about/licence/) · [Ubuntu 24.04 runner manifest](https://github.com/actions/runner-images/blob/main/images/ubuntu/Ubuntu2404-Readme.md)

The PostgreSQL results establish only the synthetic behavior above. The contract test cases in `docs/contracts/` apply when the corresponding approved product behavior exists.
