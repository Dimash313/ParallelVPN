# Engineering foundation — PARALLEL-ENGINEERING-001

Issue [#3](https://github.com/Dimash313/ParallelVPN/issues/3) authorizes G03 development scaffolding from `80bd5d95165a119f6cbd4f19de89de3a247f676e`. This is a synthetic development environment. Health means the process responds, not that a VPN, account system or provider is ready.

## Reproduce locally

The verified baseline is Linux x86_64, Python **3.12.14**, uv **0.13.9**, Node **24.22.3** (Krypton LTS), npm **11.19.1**, Git and Make. Python 3.12 remains in security support through October 2028; Node 24 is the supported LTS line. Exact interpreter versions are in `.python-version` and `.node-version`; npm and uv versions are enforced in the manifests. Use an isolated installer such as `pipx install uv==0.13.9` for uv and an official Node distribution/version manager for the recorded Node version. uv can obtain the pinned Python interpreter if it is absent. Installation needs access to the official package registries; runtime checks use only local synthetic data.

From the repository root:

```sh
make bootstrap
make check
uv pip install --no-deps --reinstall dist/parallelvpn_*.whl
uv run --no-sync python scripts/smoke.py
python3 scripts/secret_scan.py
```

`make bootstrap` installs all three Python workspace packages and development dependencies from `uv.lock`, and the npm workspace from `package-lock.json`. npm lifecycle scripts are disabled. `make check` runs Python/TypeScript linting, strict type checks, tests, Python wheel/sdist builds, TypeScript compilation, a lock freshness check and an offline inventory check. Builds go into ignored `dist/` directories. Build tooling, including Hatchling and its transitive dependencies, is installed from the lock; `--no-build-isolation` prevents a separate floating build environment.

Installing the exact wheels produced in `dist/` with `--no-deps --reinstall` replaces editable workspace installs without resolving dependencies again. Integration smoke then exercises those built artifacts, not source-path imports. The smoke script binds an ephemeral loopback socket, starts the API, verifies its response through the compiled TypeScript client, checks bot/worker entry points, and stops the API even on failure. It requires POSIX file-descriptor inheritance; Windows is not verified. To resume editable Python development, run `make bootstrap` again.

Engineering also runs a required API-only smoke in a fresh temporary Python 3.12 venv without system site-packages. On Linux, run `python3 scripts/smoke_api_runtime.py` after `make check` builds the API wheel in `dist/`. The helper exports the locked API runtime closure and syncs hash-verified binary dependencies. It installs the built wheel without resolving additional requirements, checks package consistency and module origin, and probes synthetic `/healthz` on an ephemeral loopback socket. Startup and shutdown are bounded. The helper removes the temporary venv after the server stops.

For an interactive local health check, use two terminals:

```sh
# Terminal 1
make api
# Terminal 2
make smoke
```

The API listens at `http://127.0.0.1:9000/healthz`; Ctrl-C stops it. No `.env`, token, database, Docker daemon or account is required. The local environment consists of these processes rather than unused databases, queues or containers. There is no production deployment configuration. The TypeScript smoke client accepts only loopback HTTP URLs, blocks redirects and has a bounded timeout. The local DNS/network configuration remains the developer's responsibility.

In sandboxes that restrict loopback sockets or have read-only user caches, enable local networking and point `UV_CACHE_DIR` and `npm_config_cache` to writable temporary directories. Do not disable TLS verification or change registry sources.

## Boundaries and package ownership

| Location | Implemented behavior |
|---|---|
| `services/api` | FastAPI app factory, public stateless `GET /healthz`, fixed `{ "status": "ok", "mode": "synthetic" }`; no product routes or generated public docs |
| `apps/bot` | aiogram router with a synthetic `/health` reply; `parallel-bot --check` validates registration offline; no Bot instance, token, polling or webhook |
| `services/worker` | `parallel-worker --check` validates the installed entry point and exits; no processing loop, queue, persistence or job durability |
| `infrastructure/local` | Private TypeScript workspace with compiled loopback smoke client and local HTTP failure fixtures |
| `tests`, `scripts`, workspace root, CI | Engineering checks, lock/provenance maintenance and setup documentation |

Python packages use explicit uv workspace members. npm reserves `apps/*` and `packages/*` registration for future package owners and currently registers only `@parallelvpn/local` at `infrastructure/local`. Python-only `apps/bot` has no npm manifest. New package owners should use unique private package names, shared TypeScript settings, and regenerate the root npm lock in coordination with the workspace owner. This change neither creates nor edits `packages/branding`, `packages/ui`, `packages/motion`, frontend surfaces, visual prototypes or design/motion documents. The health schema in the smoke client is a development assertion, not a premature shared product contract in `packages/contracts`.

## Dependency provenance and licenses

`uv.lock` records Python registry artifacts and hashes, including platform-conditional dependencies; `package-lock.json` records npm tarball URLs and integrity hashes. `DEPENDENCIES.json` inventories every locked third-party release with its registry metadata URL, upstream source and declared license. `python3 scripts/dependency_inventory.py --check` compares coverage offline; `--refresh` retrieves public registry metadata and must be reviewed together with lock changes.

The four legacy PyPI metadata gaps (colorama, magic-filter, pathspec, trove-classifiers) were resolved by inspecting the license text inside hash-verified wheels. Their versions, exact artifact hashes and license evidence are recorded by the inventory generator. Metadata is provenance evidence, not a substitute for reviewing a dependency change. MPL-2.0 dependencies include certifi (runtime CA bundle) and pathspec (development/build); neither is modified. Preserve their notices and comply with source availability obligations if distributing them or modifications. No third-party sources or visual assets are copied into the project. Before redistributing dependencies, preserve applicable license/copyright/NOTICE files and review the actual distributed artifacts.

Repository license selection remains a founder decision (D12). npm `private: true` and `UNLICENSED` prevent accidental publication and make no grant of rights; this change does not select an open-source project license. The Python packages are development artifacts and are not published. None of the selected runtime/build dependencies requires a paid service.

Tool provenance, checked 2026-12-01:

| Tool | Source and license |
|---|---|
| Python 3.12.14 | [python.org](https://www.python.org/downloads/release/python-31214/), PSF license; [support schedule](https://devguide.python.org/versions/) |
| Node 24.22.3 / npm 11.19.1 | [Official release index](https://nodejs.org/dist/index.json), Node MIT plus bundled third-party notices; npm Artistic-2.0 |
| uv 0.13.9 | [astral-sh/uv](https://github.com/astral-sh/uv/releases/tag/0.13.9), MIT OR Apache-2.0 |
| Gitleaks 8.30.1 | [gitleaks/gitleaks](https://github.com/gitleaks/gitleaks/releases/tag/v8.30.1), MIT; Linux x64 archive SHA-256 `551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb`, verified against release metadata and upstream checksums |

All four Actions are MIT-licensed. Full commit pins in `.github/workflows/engineering.yml` were resolved with `git ls-remote` against the official repositories and their LICENSE files were read at those commits:

| Action | Verified upstream ref | Commit |
|---|---|---|
| actions/checkout | v6 | `d23441a48e516b6c34aea4fa41551a30e30af803` |
| actions/setup-python | v6 | `ece7cb06caefa5fff74198d8649806c4678c61a1` |
| actions/setup-node | v6 | `249970729cb0ef3589644e2896645e5dc5ba9c38` |
| astral-sh/setup-uv | v7, annotated tag peeled to commit | `37802adc94f370d6bfd71619e3f0bf239e1f3b78` |

Review and re-verify pins before updates. GitHub-hosted runner images and upstream setup downloads are not a hermetic OS supply chain; the application dependency graphs and Action implementations are pinned.

## CI and evidence

The `Engineering` workflow runs on pushes and pull requests. Both jobs explicitly check out the PR head SHA (or push SHA), have time limits, use `contents: read`, disable persisted Git credentials, and receive no application secrets. It does not use `pull_request_target`, deploy, grant write permissions, publish packages or request environments. There are two stable job/check names:

- **Engineering checks**: locked installation, lint/type/test/build, dependency inventory, installed-wheel and real loopback integration.
- **Secret scan**: pinned, hash-verified Gitleaks executable; redacted scan of all fetched Git history, including the candidate commit. The helper is Linux x64 only. It scans committed files; commit new work before using it locally. No paid Gitleaks Action or service is used.

Python tests forbid outbound socket connections; API tests use an in-memory ASGI client. They cover liveness, unavailable product routes, rejected mutation, repeated/concurrent reads, mocked bot reply failures, command filtering and unsupported CLI modes. TypeScript tests use explicitly synthetic loopback HTTP fixtures to cover schema validation, remote URL rejection, concurrent reads, HTTP failures, malformed JSON, wrong mode, redirects, timeout and unavailable listeners. No external runtime calls are necessary. Authorization, durable-job idempotency and accessibility tests become applicable when the corresponding behavior/UI is implemented; they are not claimed here.

The Draft PR records exact base/head, actual local counts, GitHub run URLs, changed files and limitations. Green local checks alone do not prove actual GitHub CI. No independent audit or founder acceptance is implied. Once actual checks exist, the repository owner must configure and verify these check names in branch protection; this change does not modify rulesets. G03 remains pending that owner action and exact-head independent review.

## Explicit limitations

No authentication, account lifecycle, entitlements, provider adapter, database/migrations, durable worker, subscription links, Telegram transport, payment flow, production credentials, real customer data or server provisioning exists. P-ID/P-LIFE/P-PAY/P-DATA remain blocking gates for affected work. Real provider compatibility, availability, operational readiness, legal/commercial release and the project license remain unresolved. Dependency inventory and secret scanning do not prove absence of vulnerabilities or all secret types. Only the documented baseline and CI runner are verified; other operating systems and runtime versions require their own evidence.
