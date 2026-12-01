# ParallelVPN — engineering rules

## Authority and workflow
- Founder approves product decisions, paid resources, release and merge. CTO coordinates scope, sequencing and integration.
- Proposed workstreams: CTO & Product; Design & Motion; Backend & Infrastructure; Frontend & Telegram; Independent Audit. Do not assume staff, automation or permissions exist.
- Read STATE.md and relevant docs before work. Work from current main in a scoped branch; one cohesive change per PR; use draft PRs for incomplete work.
- No direct main pushes after initialization, force pushes, bypassing repository protections, self-approval presented as independent review, or automated merges.
- Each PR states scope, base/head, changed files, tests actually run, unresolved risks and acceptance criteria. Never fabricate evidence.
- Independent audit reviews exact head; material new commits require re-review. Only founder merges.
- Update STATE.md with verified progress and decisions. Conflicts between approved documents require CTO clarification, not silent changes.

## Engineering
- Prefer minimal modular architecture, shared UI and contracts; avoid premature microservices and duplicated logic.
- No production credentials, actual subscription URLs, customer data, real payment processing or server provisioning in development.
- No paid dependency, paid service or production deployment without explicit founder approval.
- Confirm licenses and provenance; pin dependencies with lockfiles, third-party Actions to full commit SHAs; use least privilege.
- Tests must cover happy path, failure, authorization, concurrency, idempotency and accessibility as applicable. Mocks must be explicitly labeled; no mock behavior represented as production readiness.
- No unverified promises about privacy, connection availability, speed or client compatibility.
- Commercial release requires independent review, verified operational and legal readiness, and an eligible authorized operator.
