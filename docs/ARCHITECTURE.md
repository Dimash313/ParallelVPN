# Architecture

## Logical design
Proposed modular monolith: Python/FastAPI core, aiogram Telegram adapter, PostgreSQL persistence, React/TypeScript shared customer/admin surfaces, Astro public site, Docker Compose for local development and GitHub Actions for CI. Select supported versions and validate licenses before implementation.

All customer surfaces communicate with the same authenticated Core API. The admin UI is a client of the API, not a database or network-management peer. A worker performs durable asynchronous reconciliation and notifications. The VPN provider adapter isolates provider API and normalized account/device/quota states. Remnawave/Xray are candidate maintained components subject to documentation, compatibility and license review. Network routing and production deployment are separate decisions; availability is not guaranteed.

The [Parallel Core strategy](PARALLEL-CORE.md#architecture-and-ownership) names the existing business authority Business Core and records a future Network Core boundary, including Control Plane and Data Plane responsibilities. The modular monolith, provider adapter and current contracts govern affected work. The strategy records logical ownership and leaves implementation and provider approval to separate decisions.

## Planned repository layout
- apps/bot, apps/mini-app, apps/website, apps/cabinet, apps/connect, apps/admin
- services/api, services/worker
- packages/ui, packages/motion, packages/branding, packages/locales, packages/contracts
- infrastructure, tests, docs

These are planned boundaries, not existing components. Shared frontend packages must not expose secrets. Reuse one customer UI where feasible instead of maintaining redundant applications.

## Data ownership
Core owns account identifiers, plans, entitlements, payment ledger, referrals and notification preferences. Provider owns authoritative network-side usage and supported registrations. Store explicit mapping and reconciliation state. Separate sensitive access material from general profile records; avoid collecting browsing activity. Define retention before collecting data.

## Contracts and reliability
Versioned typed contracts, authenticated server-side authorization, explicit error schemas, idempotency keys and durable event processing. Reconcile provider and Core state; retry bounded transient failures with backoff and deduplication. Expose data freshness and honest degraded states. Use atomic transactions for ledger and entitlement changes. Test rollback, replay and duplicate delivery.

## Development
Local synthetic fixtures and fake provider/payment adapters only; no live secrets or purchases. Add real integrations in reviewed staging work after provider policies and operational requirements are verified. Production topology, domains, capacity, costs and deployment are not approved here.

## Contract boundaries
P-ID, P-LIFE, P-PAY and P-DATA in PRODUCT.md are mandatory reviewed specifications before affected work, as mapped in ROADMAP.md. Record versioned permissions, state transitions, data ownership, error states and requirement-to-test traceability. Never trust client-supplied ownership. Separate admin/support permissions from customer access. Keep ledger and entitlement updates transactional, replay-safe and auditable; reconcile mismatched or out-of-order events without granting unverified entitlements. Provider observations carry timestamp and known/unknown status; no inferred device presence. Define quota units, renewal/reset and precedence rules in P-LIFE before implementation. P-DATA records each field, purpose, processor, owner, access and retention; exclude sensitive access material from logs, analytics and support artifacts. Only synthetic development data until the relevant privacy and staging gates are met.

## Acquisition boundary (P08, proposed design)
[Founder decision #117](https://github.com/Dimash313/ParallelVPN/issues/117). Add a cohesive logical module in the existing Core after reviewed P-ACQ acceptance, not a separate user database, payment ledger, identity service or referral engine. Core owns opaque campaign codes, versioned campaign/assignment/terms and one eligible attribution decision per verified account/environment; derive confirmed events and aggregate analytics from the authoritative Identity mapping, Lifecycle activation facts and Payments ledger/adjustments via the shared transaction boundary and durable outbox. Public link parameters are candidate source data, never proof or authority. Serialize qualification, campaign capacity/budget, replay and corrections under reviewed shared key order, with no campaign-to-account inversion. Separate paid attribution from reward issuance. Distinguish attributed/pending/confirmed/rejected/billable, actual spend vs commitments and forecasts; exact money and currency rules, no automatic contractor payout. Proposed first eligible touch, detailed collision/qualification/window, event and budget policy remain open in #117. Owner administration uses explicit operation grants and fresh target-bound proof; partner projection uses separate reviewed scoped enrollment, current assignment and aggregate allowlist only. No raw customer identifiers, payments, secrets or internal financials in partner outputs; no tracking fingerprints or re-linking erased accounts. Follow P-DATA before collection and on deletion, archive, logs and derived aggregates. No runtime or schema authorization here.
