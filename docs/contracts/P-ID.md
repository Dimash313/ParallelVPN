# P-ID · Identity, sessions and permissions

Candidate **v0.1**, pending CTO and Backend technical review and founder acceptance. Covers D05 and the P-ID gates in [Product](../PRODUCT.md), [Architecture](../ARCHITECTURE.md) and [Security](../SECURITY.md). Interface names and decision alternatives here are proposals. Reviewed identity, recovery and session policies are required before implementation.

**ID-01 · Verified identity.** The Core issues an opaque account ID and owns the unique mapping from a verified Telegram subject to that account. Verify the signature for the chosen Telegram surface on the server using that surface's approved verifier. Enforce freshness, audience and operation binding, and consume the proof atomically once. Resolve the account from that mapping or an authenticated session. A claimed account ID, forwarded payload, display name or username grants no access. Concurrent attempts to link a subject to different accounts produce one winner and one conflict. Any linking or recovery flow must preserve that invariant and revoke sessions affected by a successful identity change.

**ID-02 · Session and recovery.** A candidate session has `session_id`, subject, scope, issued time, last activity, absolute expiry and revocation state. Check expiry and revocation at each authorized request. Rotate sessions after reauthentication and privilege changes. Require recent, operation-bound reauthentication for linking or unlinking, recovery, other-session revocation and changes to sensitive access. Log actor, action, reason, timestamp and outcome with the [P-DATA](P-DATA.md) rules. For browser cookies, require secure/HttpOnly settings, a reviewed SameSite policy and CSRF protection for mutations. Rate-limit proof submission, recovery and sensitive operations. A failed recovery leaves identity, grants and sessions intact.

| State | Candidate transition | Authorization result |
|---|---|---|
| No session | Verified fresh proof → active | Only public operations until proof succeeds |
| Active | Idle or absolute expiry → expired; explicit logout, recovery, identity/role change → revoked for affected sessions | Evaluate role and resource ownership per request |
| Expired or revoked | Fresh proof can create a new session | Deny old session and any refresh/replay |
| Pending recovery | Verified recovery plus required approvals → versioned identity change and revocation; rejection or timeout → no change | Never grants access to the target account by itself |

**ID-03 · Permissions.** Enforce ownership and grants in the API for every call. Deny unspecified actions. Admin/support roles do not inherit customer access to another account. An actor can only see the fields necessary for the granted operation.

| Operation | Owner | Support | Admin |
|---|---|---|---|
| Read profile, entitlement and registered devices | Own account | Redacted case summary with case grant | Redacted audit/operations view with scoped grant |
| Link, recover, manage sessions or request deletion | Own account with reauthentication and reviewed recovery policy | Record case and status with case grant | Explicit separately reviewed recovery approval only, no impersonation |
| Read or rotate access material | Own account, reauthenticate for sensitive access | Deny | Deny in general admin surface |
| Suspend or revoke entitlement, or change staff grants | Deny | Deny | Separate operation grant, strong authentication, reason and audit |
| Raw database reads, cross-account export, raw Telegram proofs | Deny | Deny | Deny in general admin surface |

**ID-04 · Proposed errors.** Use `{"code":"…","request_id":"…"}` with optional retry information for throttling. Codes are machine-readable; request IDs are opaque. Never echo proof, token, owner ID or role details. Missing, invalid, stale or replayed proof and expired or revoked sessions use `401 unauthenticated`; an authenticated actor missing an operation grant uses `403 forbidden`. For a customer resource absent or inaccessible by ownership, return `404 not_found` in both cases. An already-linked subject uses `409 link_conflict` only after verification, without exposing the other account. Use `429 rate_limited` for exhausted limits and `503 unavailable` if proof or authorization cannot be verified. Fail closed on new or changed grants.

| Open decision | Alternatives to review |
|---|---|
| ID-D1 · Cabinet browser login | One-time Telegram confirmation bound to a browser challenge; or reviewed Telegram web login flow. Select audience, nonce handling and replay store before implementation. |
| ID-D2 · Recovery without original Telegram access | Disable recovery without verified access; or vetted manual recovery with independent approval and evidence minimization. Never auto-link by username. |
| ID-D3 · Session and role policy | Opaque server-side session or short signed session with server-checked revocation/version. Approve idle, absolute, proof and reauthentication windows, revocation scope and rate limits. Choose case-grant expiry, role combinations and approval policy. |

| Future synthetic test | Required expected result |
|---|---|
| ID-T1 → ID-01/04 | Valid current proof works once. Bad signature, wrong audience, stale or replayed proof grants nothing, including parallel replay. |
| ID-T2 → ID-01/02 | Competing links leave one mapping. Unauthorized or rejected recovery has no side effects. Accepted recovery revokes affected sessions atomically. |
| ID-T3 → ID-02/04 | Expiry boundary and revoked sessions reject access/refresh. Sensitive mutations require fresh reauthentication and valid CSRF protection where applicable. |
| ID-T4 → ID-03/04 | Cross-account access, support scope escalation, ungranted admin operations and access-material export fail. Missing and foreign customer resources give the same response. |
