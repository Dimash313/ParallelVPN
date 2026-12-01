# P-PAY · Payment orders and adapter routing

Candidate **v0.1** for D07, D11 and G07 preparatory review. P-PAY and the relevant identity, lifecycle and data contracts require acceptance before product implementation. This increment contains a read-only fixture adapter and an in-memory routing registry. It creates no orders, ledger entries or entitlements. [Product](../PRODUCT.md) · [Architecture](../ARCHITECTURE.md) · [Security](../SECURITY.md) · [Roadmap](../ROADMAP.md) · [P-ID](P-ID.md) · [P-LIFE](P-LIFE.md) · [P-DATA](P-DATA.md)

## PAY-01 · Order identity and amount

The Core would generate an opaque `order_id` for the account resolved through P-ID. At creation, snapshot `account_id`, plan and terms revision, channel, `provider_id`, currency metadata and expected total. Attach an immutable provider-scoped order reference once confirmed. A retry keeps the provider identity of the existing attempt. Starting over with another provider requires a separately authorized order after resolving the old attempt. A browser return or a client-supplied account, plan, amount, currency or provider status never establishes ownership or settlement.

Represent money as `{minor_units, currency_code, minor_unit_exponent}`. `minor_units` is an exact integer, serialized as a decimal string if the wire format must cross JavaScript's safe integer range. Examples in tests and design reviews use synthetic units. Resolve allowed codes and their exponents from reviewed metadata and snapshot them with the order. Reject fractional, signed purchase amounts, unsupported codes, inconsistent exponents and overflow. A zero total would require an explicitly approved policy. Perform exact same-currency comparisons and arithmetic. No implicit rounding, conversion or inference from locale or channel. Storage bounds and user-facing formatting are pending review.

## PAY-02 · Trusted events and replay

The adapter would verify server-to-server provenance using the provider's supported mechanism before returning a typed observation. Candidate checks include signature and freshness, intended environment and merchant, and authoritative status via a scoped query when required. A return page, unsigned payload or normalized fixture is not proof. Resolve events using the stored provider ID and its scoped reference. Match account, plan version, currency metadata and total against the immutable order. When a provider cannot echo account or plan, require a previously established server-side binding from its verified order reference to that exact snapshot. Quarantine mismatches, unknown references and contradictory evidence without granting access.

Separate command replay from event replay. A Core command key is scoped to actor and operation and bound to an input fingerprint. Same key and input returns the same recorded result, while a different input conflicts. An incoming event key is scoped to provider and merchant/environment and unique for the normalized event. Retain a digest of the accepted facts under P-DATA. Same key and facts is a no-op, changed facts under the same key are quarantined. Also deduplicate semantic operations with stable provider transaction, refund or reversal references because different delivery IDs can describe the same movement. Where stable identity or authoritative order cannot be determined, hold for reconciliation. An ambiguous external operation remains pending. Retry only under verified provider idempotency semantics and the original key, or reconcile before any new attempt.

## PAY-03 · State, adjustments and atomicity

Use a durable inbox and stable order revision. When a change is verified, lock the order or compare its revision, then commit the event outcome, immutable ledger entry, affected entitlement change under P-LIFE and an outbox record in one database transaction. An error rolls back the whole transition. Deliver notifications and external requests outside this transaction. A restart and replay must lead to the same state without duplicate grants, ledger entries or refund requests. Manual review follows the same verification and audit boundary.

| Customer status | Verified meaning and candidate transition |
|---|---|
| `pending` | Awaiting authoritative evidence, including redirect, uncertain provider response or missing causal event. Remains pending during provider outage with freshness and next action. |
| `paid` | Exact expected amount confirmed for this order and the Core transaction committed. A stale pending or failed callback cannot erase this result. |
| `failed` | Definitive failure for the attempt. A later contradictory success goes to reconciliation before any state change. |
| `partially_refunded` | One or more confirmed adjustments leave a positive refundable balance. A request or pending adjustment alone does not change the customer status. |
| `refunded` | Confirmed adjustments exhaust the captured amount. Preserve the original settlement record. |
| `disputed` | Conflicting evidence or provider dispute awaits verified resolution. Present the review state without promising an outcome. |
| `reversed` | Authoritative reversal has been reconciled and recorded with a compensating entry. Its entitlement effect follows accepted P-LIFE and refund/reversal policy. |

Use stable adjustment references and validate the currency and original settlement link. A partial or full refund has an exact positive amount. Reserve pending requests and sum confirmed refunds plus other overlapping confirmed adjustments under the order lock so concurrent attempts cannot exceed the remaining refundable amount. Reflect provider overlap or chargeback accounting as a review case when it cannot be determined reliably. A confirmed reversal adds a compensating record instead of rewriting history. Unknown adjustment order, a refund before settlement, stale snapshots, missing sequence information and provider failure require an auditable reconciliation state. Resolve using verified provider history and supported sequence/version evidence. Do not use timestamp order alone or automatically retry an ambiguous refund. Use bounded retries for safe reads and escalate terminal inconsistencies with redacted status.

## PAY-04 · Provider adapters and admin policy

Core routes through a stable provider ID and typed capability descriptor. A new integration supplies a new implementation and registration. The Core keeps ownership, matching, state transitions and ledger semantics independent of vendor schemas. A registration declares supported **pairs** of channel and currency metadata, plus capabilities such as confirmed event delivery, status lookup, request idempotency, full/partial refunds and reversal events. Verify each claim before enabling it. Missing support is an explicit capability gap, with a reviewed operating procedure required before use.

Candidate typed boundary for later review:

| Operation | Proposed input/output and responsibility |
|---|---|
| `describe` | Immutable provider identity, supported route pairs and declared capabilities. |
| `begin_order` | Takes a Core order snapshot and stable request key. Returns a typed attempt outcome and approved provider reference or status. A selection alone creates no order. |
| `verify_event` | Takes provider-specific evidence through a restricted ingress. Returns a normalized verified observation or a safe error code. |
| `read_events` | Takes the stored provider identity/reference and returns scoped observations for reconciliation. The code here returns synthetic fixtures only. |
| `request_refund` | Takes the original route, exact adjustment amount and stable request key. Availability depends on the reviewed capability and policy. |

The operator may configure state, a subset of supported route pairs and nonnegative display order for already integrated providers. Sort eligible enabled providers by display order, then provider ID. Recheck policy at durable new-order admission so stale options cannot create orders after a disable request. An unavailable option returns an explicit error instead of switching providers automatically. The synthetic registry supplies metadata and routing decisions in memory. The future admin API owns persistent policy, revision checks, authorization and audit.

| Provider state | New-order selection | Historical operations |
|---|---|---|
| `enabled` | Eligible for configured pairs | Resolve the stored provider ID and check supported capabilities. |
| `draining` | Omitted and rejected. Entry to this state stops new admissions. | Keep verification, pending-order status, refunds and reconciliation available for existing records. Track unresolved work. |
| `disabled` | Omitted and rejected. Default for new registrations. | Keep the identity and route for historical lookup, late events and permitted historical operations. A new refusal or outage stays visible as unavailable. |
| Removal | Outside the admin toggle. Never reuse a provider ID. | Keep an auditable identity and a reviewed way to resolve retained records. Permanent retirement requires explicit approval after verifying obligations, capabilities and retention. |

Proposed disable flow is `enabled → draining → disabled` after reviewed clearance of active work. Re-enable only after capability, configuration and policy checks. The in-memory `configure` primitive accepts a trusted state snapshot and cannot verify historical backlog or approve a transition. Disabling does not mutate stored routes, auto-cancel orders or imply that credentials can be revoked immediately. Refund eligibility and access remain subject to separate authorization and policy.

## PAY-05 · Permissions, errors and data boundaries

| Actor | Candidate permission |
|---|---|
| Customer | Read owned orders and submit requests under approved refund policy. No provider configuration, event confirmation or ledger overrides. |
| Support | Redacted case view with a case grant and escalation to an authorized operator. No configuration, refund execution or access to credentials. |
| Billing configuration operator | Explicit `billing.providers.manage` grant, strong authentication and recent reauthentication. Change an integrated provider's policy, with stale revision conflicts and explicit reason. Cannot install adapters or view/set secrets. |
| Reconciliation/refund operator | Separately scoped reconciliation/refund permission with required evidence and approval. No bypass of matching or event verification. |
| Adapter or worker | Narrow machine permissions for verified ingress or scoped reconciliation. No admin or cross-account customer access. |

Commit actor, operation, provider ID, before/after non-secret policy, revision, coded reason, time, opaque request ID and outcome in an audit trail. Validate and minimize any free-text notes. Deny unspecified actions and separate policy changes from refund authority. Provider credentials live outside editable policy, UI and logs, scoped to the adapter and authorized environment. Redact raw events, headers, payment data, merchant secrets and external checkout details from logs, errors, analytics, support and exports. Approve retention, subject deletion, processor boundaries and applicable exceptions with P-DATA before real collection.

Use P-ID's `{"code":"…","request_id":"…"}` envelope. Authentication and ownership failures follow P-ID. Invalid amounts or routing inputs give `422 invalid_input`. Unavailable routing, stale configuration, or changed idempotency input give `409 provider_unavailable`, `409 configuration_conflict` or `409 idempotency_conflict`. Map unknown/disabled customer-facing provider choices to the same safe response. `503 unavailable` indicates a temporary failure before a command can be accepted. An already recorded uncertain outcome stays visibly pending. Never expose vendor error bodies, credentials, account links or tracebacks. Registry errors in this increment are internal fixed codes with no caller inputs or vendor causes attached.

## PAY-06 · Channel review and open decisions

Review Telegram digital-goods payments against the current Telegram rules before any real integration. Verify the permitted instrument, pricing display, refund and customer support requirements for the Telegram surface. A separately authorized web checkout requires its own review of channel independence, provider terms, operator eligibility and jurisdiction. Do not route Telegram purchases to the web to evade platform requirements. No circumvention of age, identity verification or payment rules. [Telegram digital-goods requirements](https://core.telegram.org/bots/payments-stars)

| Open decision | Technical and product review |
|---|---|
| PAY-D1 · Pricing and terms | Choose plan prices, currency metadata and limits, renewal timing and consent, expiry, promo handling and display terms. No price or renewal defaults selected. |
| PAY-D2 · Refunds and reversals | Review full-only vs eligible partial refunds, customer and staff permissions, time windows, entitlement effects, dispute handling and operator approval thresholds. No refund policy selected. |
| PAY-D3 · Provider and operator | Review allowed channel-specific options, documented provider capabilities and current platform rules, applicable jurisdiction, processor terms and lawful eligible operator. No provider or jurisdiction selected. |
| PAY-D4 · Operating policy | Choose durable config revisions, approvals for drain/retirement, retry/backoff and escalation bounds, monitoring, incident and reconciliation owners, and retention with P-DATA. |

## Test traceability

| Test | Evidence or expected future result |
|---|---|
| PAY-T1 → PAY-01/02 | Future. Incorrect account, plan, amount, exponent or currency, unverified origin, mismatched merchant, unsigned redirect and unknown reference never settle an order. |
| PAY-T2 → PAY-02/03 | Future. Duplicate and concurrent delivery, reused key with changed facts, semantic duplicates and crash between writes have one durable outcome. Retrying an ambiguous provider operation never creates a second movement. |
| PAY-T3 → PAY-03 | Future. Out-of-order settlement/refund/reversal, duplicate refunds, competing partial refunds, over-refund and failed entitlement update preserve the ledger and correct customer status. |
| PAY-T4 → PAY-02/03 | Future. Unsupported/missing evidence, provider failure and reconciliation failures preserve pending, failed or disputed status as appropriate. No unverified grant or silent state regression. |
| PAY-T5 → PAY-04 | Implemented with fixtures. Duplicate registration fails, unknown/disabled options are rejected, exact route pairs and deterministic ordering apply, capability discovery and historical routing survive drain/disable, and re-enable restores only allowed choices. |
| PAY-T6 → PAY-04/05 | Implemented with fixtures. Unsupported reconciliation, malformed/misrouted responses and adapter exceptions fail without details or logs. Future coverage includes admission/configuration races, admin/support authorization, stale revisions, audit and end-to-end redaction. |

The implemented tests cover only the isolated registry and read-only fixture adapter. Review the policy candidates before implementing checkout, persistent admin configuration, verified ingress, refunds, ledger or entitlements. Reproduce from the repository root with `uv run --no-sync pytest tests/test_billing_registry.py` after `make bootstrap`.
