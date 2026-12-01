# P-LIFE · Entitlements, quota and devices

Candidate **v0.1**, pending CTO and Backend technical review and founder acceptance. Covers D06 and the G04/G05 boundaries in [Product](../PRODUCT.md), [Architecture](../ARCHITECTURE.md) and [Roadmap](../ROADMAP.md). All transitions below are proposed. Commerce inputs and provider capabilities require their own review under P-PAY and G05.

**LIFE-01 · Candidate state precedence.** Core owns the entitlement, expiry, policy and monotonic revision. Compute the effective state at a server UTC instant; evaluate rows top to bottom. Keep operational and provider-sync status separate. Expiry and quota can still be reported when a higher-precedence gate blocks access.

| Priority and state | Condition | Permitted transition or outcome |
|---|---|---|
| 1 `revoked` | Explicit irreversible revoke of this grant | Terminal for this grant. A late update or extension cannot reactivate it. Separate approved issuance may create a new grant. |
| 2 `suspended` | Authorized hold with reason | Authorized release re-evaluates all lower gates. Renewal or a counter update does not release the hold. |
| 3 `pending` | Activation has no confirmed grant yet | Only verified, authorized activation can establish a grant. Outage, delay or unverified input preserves pending. |
| 4 `expired` | Activated grant and server time `now >= expires_at` | Authorized extension may restore eligibility under the renewal policy. |
| 5 `exhausted` | Current period has conclusive usage evidence `used_bytes >= limit_bytes`, including zero limit | Reviewed reset or quota update may restore eligibility, subject to higher gates. |
| 6 `active` | Activated and no preceding condition is established | Eligible under Core policy only. Network availability and counter freshness are separate facts. |

Previously established exhaustion stays in effect for the same period until verified correction or reset. Unknown current-period usage gives an indeterminate quota decision, never a fabricated known balance. Confirmed provider outage does not change Core expiry or silently lift a restriction. Trial eligibility is an atomic one-time decision per account, including concurrent requests. A repeat request returns the existing decision rather than issuing a second trial.

**LIFE-02 · Measurement.** Store nonnegative integer bytes with a checked range. A candidate wire format uses decimal strings for `limit_bytes`, `used_bytes` and `remaining_bytes` to avoid client precision loss. Compute remaining as `max(0, limit - used)` on a known matching period; unknown values use `null`, not zero. Display rounding is presentation only and does not affect enforcement. Store zone-aware UTC timestamps, `period_id`, `observed_at`, `received_at` and source. Usage status is `fresh`, `stale` (keep last observation marked with its age) or `unknown` (missing/unsupported/current period unmatched). Only verified observations matched to the period advance the counter. Repeated, stale or out-of-order observations do not silently overwrite current data; counter regressions require reconciliation. A registration is a provider-confirmed registration when supported, with its own timestamp/support state. It never proves live presence. Expose unknown or unsupported device fields explicitly.

**LIFE-03 · Writes and errors.** Apply lifecycle writes and their audit/reconciliation records in one transaction at the current revision. Lock or compare-and-swap the grant before accepting a state change. Bind an idempotency key to operation, actor and input fingerprint: same key and input returns the original outcome, different input gives `409 idempotency_conflict`. Recheck revocation and suspension after lock acquisition. A competing valid renewal cannot resurrect a revoked grant, whichever request commits first. Use the [P-ID](P-ID.md) error envelope, `422 invalid_input` for malformed units or bounds, `409 state_conflict` for stale revision or disallowed transition, and `503 unavailable` with retry guidance if an operation requires unavailable provider evidence. Reads may return the Core state with `pending`, `degraded` or `failed` reconciliation and timestamp, without implying applied provider changes. Authorization errors follow P-ID.

| Open decision | Alternatives to review |
|---|---|
| LIFE-D1 · Trial and period policy | Decide eligibility checks, duration, quota and device cap with product review. Compare account-anchored periods with plan calendar periods. Choose renewal extension from current expiry or restart from verified activation, counter carryover/reset and tie behavior at period boundaries. No trial or price values are selected here. |
| LIFE-D2 · Reporting and stale enforcement | Decide IEC vs SI display units and precision, freshness thresholds and tolerated observation skew. Compare blocking new grants/access-material changes on stale or unknown observations with a bounded grandfathering policy for existing grants. Never turn missing usage into zero. |
| LIFE-D3 · Devices and reconciliation | Enforce confirmed registrations if the provider can identify and revoke them reliably, or mark enforcement unavailable and withhold unsupported claims. Review retry budget, correction authority and terminal failure handling at G05. |

| Future synthetic test | Required expected result |
|---|---|
| LIFE-T1 → LIFE-01/02 | Just before/at/after expiry and zero/exact/exceeded quota match precedence and clamp remaining. Suspension/revocation win across overlaps and unknown usage. |
| LIFE-T2 → LIFE-01/03 | Two trial requests persist one decision. Renewal racing revocation leaves revoked. Duplicate operation is replay-safe, mismatched key fails and failed writes roll back together. |
| LIFE-T3 → LIFE-02/03 | Out-of-order, duplicate, stale, regressing and previous-period observations cannot falsify the current counter. Reset and rounding preserve enforcement units. |
| LIFE-T4 → LIFE-01/02/03 | Outage, pending activation, terminal error and later reconciliation expose truthful status and freshness. Unsupported device/presence data stays unknown and notifications require confirmed registration. |
