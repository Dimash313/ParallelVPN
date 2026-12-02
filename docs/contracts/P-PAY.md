# P-PAY · Payment orders and adapter routing

**Candidate v0.2** for D07, D11 and G07 technical review. The transaction rules align P-ID v0.4 and P-LIFE v0.3 at the specification level. Product implementation requires versioned acceptance, agreement on the shared boundary and authorized technical sign-off. Existing executable coverage is limited to the read-only synthetic adapter and the in-memory route registry. [Issue #52](https://github.com/Dimash313/ParallelVPN/issues/52) · [Product](../PRODUCT.md) · [Architecture](../ARCHITECTURE.md) · [Security](../SECURITY.md) · [Roadmap](../ROADMAP.md) · [P-ID](P-ID.md) · [P-LIFE](P-LIFE.md) · [P-DATA](P-DATA.md)

## PAY-01 · Order identity and amount

The Core generates an opaque `order_id` for the account resolved through P-ID. At durable admission, bind it to the exact accepted quote, account and realm, channel, `provider_id` and merchant/environment scope, currency metadata and total, configuration revision, and immutable P-LIFE terms (duration, slots, quota, period rule and target grant/period/revision where applicable). Attach the immutable provider-scoped order reference once verified. A quote expires at `now >= expires_at` before admission. Changes to the selection, applicable terms or target require a fresh quote and explicit reconfirmation. An admitted order keeps its snapshot after quote expiry or policy publication. Apply only the authorization and timing rule bound to that order. A retry keeps the original route. A new provider requires a separately authorized order after resolving the old attempt. A browser return or a client-supplied account, plan, amount, currency or provider status never establishes ownership or settlement. [P-LIFE LIFE-01](P-LIFE.md#life-01--approved-direction-versioned-terms-and-state)

Represent money as `{minor_units, currency_code, minor_unit_exponent}`. `minor_units` is an exact integer, serialized as a decimal string if the wire format must cross JavaScript's safe integer range. Examples in tests and design reviews use synthetic units. Resolve allowed codes and their exponents from reviewed metadata and snapshot them with the order. Reject fractional, signed purchase amounts, unsupported codes, inconsistent exponents and overflow. A zero total would require an explicitly approved policy. Perform exact same-currency comparisons and arithmetic. No implicit rounding, conversion or inference from locale or channel. Storage bounds and user-facing formatting are pending review.

## PAY-02 · Trusted events and replay

The adapter verifies server-to-server provenance before a typed observation can become authoritative. Verification requirements include the approved authentication and freshness checks, intended merchant and environment, and a scoped status query when required. In offline tests an explicitly injected verifier supplies a synthetic verdict. A payload or fixture cannot declare itself verified. Resolve the stored route and reference and match the expected account, terms, currency metadata, amount and causal references to the immutable order. When a provider cannot echo account or terms, require an existing server-side binding from the verified provider reference to that exact snapshot. Unknown references, mismatches and contradictions stay in redacted quarantine or reconciliation without granting access.

Separate command replay from event replay. A command key is scoped to verified actor, realm and operation and bound to a canonical fingerprint of the exact target and inputs, including quote/expected revision as applicable. Lookups are provisional until the final serialized authorization check. The same key and input can return the allowed redacted recorded result without another effect. Changed input conflicts for an authorized caller. A revoked, expired or foreign caller cannot obtain historical result or conflict details. A replay confers no fresh authority and returns no access material or checkout secret.

Scope the incoming delivery key to provider, merchant and environment. Compare a digest of stable normalized facts under P-DATA. Identical deliveries have one effect. A reused key with changed facts is quarantined. Also deduplicate the logical settlement, refund or reversal by its stable scoped financial reference, even across different delivery IDs. Contradictory facts for that reference require review. When stable identity or causal order is unknown, retain the pending outcome for reconciliation. Retry an ambiguous external effect only with the original attempt and key under verified idempotency semantics and any required current authority. Otherwise reconcile before another attempt.

## PAY-03 · State, adjustments and atomicity

### PAY-03.1 · Shared ordering and final authorization

Use one serialization boundary for any PAY transition touching identity or lifecycle. It covers admission, acquisition, adjustment and reconciliation alongside block, deletion, revoke, hold/release and competing trial or renewal. Take keys in this sequence and keep a stable order within each class, including both actor and target where applicable. [P-ID ID-02](P-ID.md#id-02--sessions-reauthentication-and-revocation) · [P-LIFE LIFE-03](P-LIFE.md#life-03--devices-trial-and-overlapping-operations) · [P-LIFE LIFE-04](P-LIFE.md#life-04--authorization-reservations-and-reconciliation)

1. Verified subject and account keys, including the account boundary when the target grant or order does not exist yet.
2. Applicable session and grant keys, including lifecycle grants and staff operation grants needed by the decision.
3. Required proof and challenge keys.
4. Order and other resource keys. Take order keys first in stable order, then the applicable routing policy, quote, reservation, event, ledger and outbox keys in a common stable order. Apply order revision checks here. The account boundary serializes missing records, with uniqueness enforced at commit for reservation, command and event identities.

A worker can look up an immutable order-to-account reference without a lock to identify the keys, then revalidate that binding under the shared boundary. A path holding only an order or configuration resource may never acquire an earlier key or enter lifecycle in that transaction. A policy publish can lock its configuration resource alone. Work involving both an order and policy enters the common order. A conditional write is equivalent only if it enforces the same current authorization, revision and uniqueness predicates atomically and introduces no order-to-account dependency.

After acquiring all contested locks, read current state and sample advancing trusted UTC. Recheck actor or machine scope, ownership, session/grant revocation and expiry, exact operation proof where required, account block/deletion, lifecycle hold/revocation, quote and evidence validity, stored binding and relevant revisions. Apply `now >= deadline` to applicable expiries. Request arrival, delivery timestamp and transaction-start time do not substitute for the final check. Unverifiable authorization or clock fails closed. Keep the transaction bounded and keep the relevant locks through commit. Consume any required human proof in the same transaction as the authorized command. Use the same boundary for redacted replay/status disclosure. Preserve ID-02 requirements for cookie-authenticated mutations.

Separate a human request from later verified observations. Admission or an explicit adjustment requires the actor's current authority and any required exact proof. A verified result for an existing attempt can be recorded under a narrow machine scope without impersonating the customer or replaying their proof. Such authority covers evidence and reconciliation for the bound attempt only. Any entitlement application still checks the exact admitted authorization and current account/grant gates under the shared boundary. Any deferred action requiring authority rechecks it before dispatch. Keep transitions that depend on unresolved worker or post-revocation bookkeeping policy disabled until the authority and retention boundaries are approved. [P-ID ID-05](P-ID.md#id-05--errors-and-p-data-alignment)

### PAY-03.2 · Admission and successor reservation

Recheck the quote, route, target and eligibility at durable admission, then create the order and any required LIFE-04 successor reservation atomically. Bind the reservation to account, grant and predecessor period/revision, accepted quote/order snapshot and command fingerprint. One unresolved reservation or acquired successor occupies a position. Concurrent choices conflict, while an authorized exact replay observes the same admission. A successful verified acquisition converts the reservation to the one successor in the same transaction. Activation and access follow the separate P-LIFE gates.

Hold-first denies new admission. An admitted but unacquired order that cannot apply under hold, block, deletion, grant revocation or a stale target remains in reconciliation under the applicable authority. A previously acquired successor follows LIFE-02, including booked cutover during a hold. A final resolution releases an unapplied reservation only when authoritative evidence and accepted policy establish no remaining claim to it. Timeouts, outage, quote expiry after admission, restart or ambiguity leave the reservation intact. A late contradiction after release returns to reconciliation under the original order. It cannot take a newer reservation, rebase to a new target or cause a second term. A new payment attempt or entitlement issuance requires its own authorization.

### PAY-03.3 · Verified application, rollback and reconciliation

Commit the applicable verified inbox outcome, immutable ledger entry, order revision, LIFE transition or reconciliation outcome, reservation update, command replay result, minimized audit and durable outbox work in one database transaction. The authoritative settlement fact and entitlement outcome are distinct. If settlement is verified but the grant transition is blocked, commit any permitted verified accounting entry and the reconciliation state without a grant or implicit refund. If evidence is ambiguous or conflicting, preserve known facts and the pending/disputed outcome without a new ledger movement based on ambiguity. Resolve through verified causal references and accepted policy. Reconciliation advances under a stable operation identity and the current order/target revision, using prior verified facts without posting the settlement again. Manual resolution uses the same verification, authorization and audit boundary.

Rollback restores the pre-transaction state, including an existing pending reservation, and yields no success receipt, proof consumption, partial ledger or external dispatch. Dispatch from committed outbox records outside the transaction and recheck authority when the operation requires it. Use stable work identities. After a lost commit response, query the scoped durable outcome before retrying. Restart and replay must lead to one committed logical outcome, with uncertain external work kept pending until verified. Local atomicity alone gives no guarantee that an external operation occurred exactly once.

| Customer status | Verified meaning and candidate transition |
|---|---|
| `pending` | Awaiting authoritative evidence, including redirect, uncertain provider response or missing causal event. Remains pending during provider outage with freshness and next action. |
| `paid` | Exact expected settlement for this order was verified and committed. Show entitlement application or reconciliation separately. A stale pending or failed callback cannot erase settlement. |
| `failed` | Definitive failure for the attempt. A later contradictory success goes to reconciliation before any state change. |
| `partially_refunded` | One or more confirmed adjustments leave a positive refundable balance. A request or pending adjustment alone does not change the customer status. |
| `refunded` | Confirmed adjustments exhaust the captured amount. Preserve the original settlement record. |
| `disputed` | Conflicting evidence or provider dispute awaits verified resolution. Present the review state without promising an outcome. |
| `reversed` | Authoritative reversal has been reconciled and recorded with a compensating entry. Its entitlement effect follows accepted P-LIFE and refund/reversal policy. |

Use stable adjustment references and validate the currency and original settlement link. A partial or full refund has an exact positive amount. Under the serialized order check, include pending adjustment reservations and confirmed adjustments once per logical movement when computing available refundable balance. Concurrent attempts cannot exceed it. If overlaps or chargebacks prevent a reliable balance, keep the case in reconciliation. A confirmed reversal appends a compensating ledger entry. Preserve the original settlement. Refund-before-settlement, unknown causal order, stale snapshots, missing sequence information and provider failure need an auditable reconciliation state. Use verified provider history and supported sequence/version evidence. A timestamp alone cannot establish causal order. Bound safe read retries and escalate unresolved cases with redacted status.

A request, verified refund, dispute or reversal supplies no authority to change a grant. Any entitlement effect requires accepted P-PAY and P-LIFE policy and a separately authorized command bound to the original settlement/order, adjustment, target grant/term and expected revision. Apply it through the same serialized boundary. A stale or mismatched command enters reconciliation or is rejected according to its authority and evidence. Keep quota, dates and access unchanged absent that command.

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
| Customer | Admit owned orders and read their redacted status under the accepted policy. Submit refund requests only under approved terms. No provider configuration, event confirmation or ledger overrides. |
| Support | Redacted case view with a case grant and escalation to an authorized operator. No configuration, refund execution or access to credentials. |
| Billing configuration operator | Explicit `billing.providers.manage` grant, strong authentication and recent reauthentication. Change an integrated provider's policy, with stale revision conflicts and explicit reason. Cannot install adapters or view/set secrets. |
| Reconciliation/refund operator | Separately scoped reconciliation/refund permission with required evidence and approval. No bypass of matching or event verification. |
| Adapter or worker | Narrow machine permissions for verified ingress or scoped reconciliation. No admin or cross-account customer access. |

Commit actor, operation, provider ID, before/after non-secret policy, revision, coded reason, time, opaque request ID and outcome in an audit trail. Validate and minimize any free-text notes. Deny unspecified actions and separate policy changes from refund authority. Provider credentials live outside editable policy, UI and logs, scoped to the adapter and authorized environment. Redact raw events, headers, payment data, merchant secrets and external checkout details from logs, errors, analytics, support and exports. Approve retention, subject deletion, processor boundaries and applicable exceptions with P-DATA before real collection.

Use P-ID's `{"code":"…","request_id":"…"}` envelope. Authentication and ownership failures follow P-ID, including indistinguishable missing and foreign resources. Use `422 invalid_input` for invalid amounts or routing inputs. For authorized, owned requests, use `409 quote_stale` for an obsolete quote, `409 state_conflict` for a stale target or occupied reservation, and `409 provider_unavailable`, `409 configuration_conflict` or `409 idempotency_conflict` for the corresponding route, configuration or replay conflict. Map unknown and disabled customer-facing provider choices to the same safe response. `503 unavailable` covers failure to verify or durably accept a command. Resolve uncertain commit results by authorized durable lookup. Report already recorded uncertainty through the pending or disputed state. Exclude vendor bodies, credentials, access and checkout material, account links and tracebacks. The existing registry reports fixed internal errors without caller inputs or vendor causes.

## PAY-06 · Channel review and open decisions

Review Telegram digital-goods payments against the current Telegram rules before any real integration. Verify the permitted instrument, pricing display, refund and customer support requirements for the Telegram surface. A separately authorized web checkout requires its own review of channel independence, provider terms, operator eligibility and jurisdiction. Do not route Telegram purchases to the web to evade platform requirements. No circumvention of age, identity verification or payment rules. [Telegram digital-goods requirements](https://core.telegram.org/bots/payments-stars)

| Open decision | Technical and product review |
|---|---|
| PAY-D1 · Pricing and terms | Approve exact subscription prices, currency metadata and limits, quote lifetime, commerce consent and display terms. Preserve manual renewal and the P-LIFE timing rule. Automatic charging requires separate acceptance. |
| PAY-D2 · Refunds and reversals | Approve full/partial eligibility, windows, adjustment precedence, customer and staff authority, dispute handling, terminal reservation release evidence and any separate entitlement command. No monetary remedy follows automatically from a hold, revocation or unappliable settlement. |
| PAY-D3 · Provider and operator | Review allowed channel-specific options, documented provider capabilities and current platform rules, applicable jurisdiction, processor terms and lawful eligible operator. No provider or jurisdiction selected. |
| PAY-D4 · Operating policy | Choose durable config revisions, approvals for drain/retirement, retry/backoff and escalation bounds, monitoring, incident and reconciliation owners, and retention with P-DATA. |
| PAY-D5 · Promotions | Future synthetic design direction starts with an optional global percentage campaign across allowed selections and leaves room for scoped durations/slots, customer categories or codes. Scheduled windows, localized opt-out-respecting notices, original/final quote display, a versioned server policy and a single best applicable discount are proposals. Eligibility, conflicts/stacking, exact rounding, limits and approval remain open. Any accepted policy affects future quotes and preserves admitted orders and acquired terms. [Founder direction, Issue #14](https://github.com/Dimash313/ParallelVPN/issues/14#issuecomment-7339638882) |

### Shared contract review gates

The candidate resolves the ordering ambiguity in PAY-03 v0.1 by placing the order check after ID-02 authorization keys, as LIFE-04 requires. No incompatible ordering remains in this text. Implementation must establish a common lock/conditional-write map and test it on the actual transaction paths, including absent rows and credential revocation. This candidate records no runtime or deadlock proof.

| Gate | Exact decision still required |
|---|---|
| Versioned acceptance and agreement | Record versioned acceptance for P-ID v0.4, P-LIFE v0.3 and the applicable P-PAY version, authorized technical sign-off and agreement on the predicates and transaction boundary in PAY-03. Issue #35 stays conditional on its own identity gates. [Issue #35](https://github.com/Dimash313/ParallelVPN/issues/35) |
| Deferred authority and deletion | Approve which admission operations need fresh proof, how bound intent is used after the initiating session ends, and the exact narrow machine authority for bookkeeping, retries and reconciliation after block/deletion. Approve what P-DATA allows to remain linked or retained and for how long. Until then, any operation requiring that authority stays disabled. Block/deletion always prevents entitlement application and the old session cannot read status. |
| Pending outcome and financial authority | Approve authoritative final evidence and actor for releasing a reservation when settlement cannot apply, and any adjustment or compensation policy. Timing changes and a move to a different grant require fresh authorization. Confirm permitted customer status and reconciliation visibility without implying access. |
| Provider and launch boundaries | Review G05 provider capabilities and G07 platform, commerce and operator policy separately. Approve P-DATA before any real collection. Fixture evidence is limited to offline behavior. |

## Test traceability

| Test | Evidence or expected future result |
|---|---|
| PAY-T1 → PAY-01/02 | Planned quote binding, trusted evidence and exact amounts. |
| PAY-T2 → PAY-02/03 | Planned command and event replay, shared lock order, post-lock checks and rollback. |
| PAY-T3 → PAY-03 | Planned adjustment contention, reconciliation and independent entitlement authority. |
| PAY-T4 → PAY-02/03 | Planned reservations, pending evidence, verified outcomes and lifecycle races. |
| PAY-T5 → PAY-04 | Existing registry fixtures cover registration, exact route pairs, deterministic routing and historical continuity. Admission/publication races remain planned. |
| PAY-T6 → PAY-04/05 | Existing adapter fixtures cover malformed/misrouted results and redacted failures. Surface authorization, audit and end-to-end redaction remain planned. |

The [synthetic test matrix](P-PAY-test-plan.md) gives the planned acceptance scenarios and identifies existing fixture coverage. Run the existing registry and read-only adapter tests from the repository root with `uv run --no-sync pytest tests/test_billing_registry.py` after `make bootstrap`.
