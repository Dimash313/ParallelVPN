# Disposable transaction boundary fixtures

The seven cases cover candidate v1 lock-key encoding for two synthetic key families. They check fixed wire and signed PostgreSQL vectors, malformed numeric inputs, sorting and deduplication of actual signed tuples, and conservative serialization of distinct full keys that share one advisory tuple. The collision is injected at the digest-prefix boundary. PostgreSQL reports the observed blocking relationship, and both full keys remain distinct in the disposable database.

Run from the repository root after `make bootstrap`, with PostgreSQL binaries supplied by `PARALLEL_PG_BIN` or on `PATH`.

```sh
PARALLEL_PG_BIN=/usr/lib/postgresql/16/bin uv run --no-sync pytest -v tests/boundary_fixtures/lock_keys.py
```

The required **Engineering checks** job runs the same command in a dedicated step on PostgreSQL 16. Its log shows each of the seven cases. A nonzero pytest exit, including a failed test, a PostgreSQL setup error or an empty collection, fails the job. The explicit path also supports a standalone run. Lint and type checking include the fixture source.

The database fixture uses the shared socket-only disposable harness. Families 230 and 231 are reserved for this fixture. The candidate's product namespaces, lock plans, repository interfaces and migration revisions are for review in [Issue #75](https://github.com/Dimash313/ParallelVPN/issues/75). The fixtures give evidence for these cases only. Actual command visibility, SQL ordering, commit ambiguity and product acceptance require the corresponding authorized implementation.
