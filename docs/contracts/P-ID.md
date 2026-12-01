# P-ID · Identity, sessions and permissions

**Candidate v0.2 for explicit founder acceptance.** This proposes D05 decisions for G04. The flows, grants and limits below are pending CTO and Backend review and founder approval. A green engineering check does not approve this contract or authorize implementation. [Product](../PRODUCT.md) · [Architecture](../ARCHITECTURE.md) · [Security](../SECURITY.md) · [Roadmap](../ROADMAP.md)

## ID-01 · Account and accepted proofs

Core owns one opaque account ID per verified Telegram numeric subject within an environment. A single unique mapping is shared by the Mini App and cabinet. Resolve ownership through this mapping and a server-side session. Ignore client-supplied account, user or role claims, usernames, display names and forwarded messages. After proof verification, find or create the account and consume the proof in one transaction. Concurrent verified requests for the same subject converge on one account. A linking conflict cannot move the subject or merge accounts.

| Surface | Proposed exchange and acceptance conditions |
|---|---|
| Telegram Mini App | The intended Core origin issues a short-lived nonce bound to a browser pre-session, environment, surface and purpose. The client submits raw Telegram `initData` and that nonce over HTTPS. The server verifies `initData` with the official procedure and verifier for its configured bot. Validate the signed fields, unique keys, subject and `auth_date` before trusting any data. Reject `initDataUnsafe`, mismatched verifiers and data for a different surface. Atomically consume the nonce and a digest of the canonical authenticated proof scoped to environment and bot. The proof digest is independent of submission encoding, nonce and purpose so another nonce, ordering or request cannot reuse it. The nonce binds the exchange and is not part of Telegram's signature. TLS, short freshness and redaction still protect against theft before first use. A lost response requires fresh Telegram proof. |
| Web cabinet | The Core issues a challenge with two bindings. A random pre-session secret stays in a host-only browser cookie, while a separate opaque one-time Telegram handle locates the challenge. The initiating browser displays a random eight-digit pairing code that is not embedded in the Telegram handle. The user enters the code from their own browser in the private chat with the configured bot, then explicitly approves or denies the named cabinet request. Code entry alone never approves a request and the code cannot redeem a challenge. The bot prompts users to approve only requests they initiated. A trusted bot update from the verified sender is required to record the subject and decision. Forwarding a handle or clicking its link gives no session. Only the browser that started the challenge may finalize it by a same-origin POST with its pre-session secret and CSRF proof. The Core consumes the approved challenge and issues a fresh session in one transaction. Reject swapped origins, browser bindings, purposes, duplicate approvals, expired or replayed challenges and callbacks from another sender once a subject is bound. |

Cabinet challenges move `pending → approved → consumed`, or `pending → denied`. At the deadline, any unconsumed state expires. Approval, denial, expiry and finalization are checked against the same locked record. Polling is read-only, reveals only status to the initiating browser and never returns an identity or credential. An authenticated browser requesting reauthentication must additionally bind the challenge or Mini App exchange to its existing session, expected subject and specific operation. An approval for sign-in cannot authorize a sensitive change. Verify current Telegram platform behavior and the permitted delivery mechanism before wiring either exchange. [Telegram Mini App validation](https://core.telegram.org/bots/webapps#validating-data-received-via-the-mini-app)

## ID-02 · Sessions, reauthentication and revocation

Use high-entropy opaque session tokens with server-side records. Store only a token verifier, account reference, session class, scope, issue/last activity/expiry times and revocation version. A proof exchange issues a distinct session and clears the pre-session. Use a host-only `__Host-` cookie with `Secure`, `HttpOnly`, `Path=/` and `SameSite=Lax`. No bearer token in URLs, browser storage, JavaScript responses or bot messages. Never relax cookie controls to work around a Mini App browser limitation. Verify the supported browser context before implementation.

For every cookie-authenticated mutation, including challenge creation/finalization, logout and reauthentication, require POST or another appropriate unsafe method, the exact expected Origin and a session- or pre-session-bound CSRF token. Reject missing or mismatched Origin and CSRF evidence. GET, HEAD and challenge polls do not issue sessions or mutate access. SameSite is supplemental. Polls and background activity do not renew idle expiry.

Require a fresh, single-use, session/subject/operation-bound reauthentication for other-session revocation, deletion, access-material changes or privileged mutations. Create it using fresh proof for the same Telegram subject. Staff also use strong staff authentication and reauthentication in a separate staff session. A successful reauthentication rotates the token and binds the operation proof to the successor session. Consume that proof atomically with the authorized write. Privilege changes revoke affected sessions. Security rotation preserves the original absolute deadline and invalidates the old token immediately. A different subject requires an explicit new sign-in and cannot replace the subject of an active reauthentication.

| Event | Proposed effect |
|---|---|
| Sign-out or session revocation | Invalidate that session and any bound unused challenge or reauthentication. Sign-out everywhere or account block invalidates all account sessions and pending proofs atomically. |
| Idle or absolute expiry | Reject at `now >= deadline`. Rotation, polls and failed requests never extend the original absolute deadline. Authenticate again with new proof. |
| Staff grant change or expiry | Re-evaluate applicable grants on each request. Revocation or a scope change invalidates affected staff sessions and their operation proofs. Customer sessions never carry staff grants. |
| Loss of original Telegram access | No identity recovery or transfer at launch without verified original access. A new device with the same verified subject uses normal sign-in. Support cannot reset identity or impersonate the owner. |
| Last verified identity and deletion | Deny self-unlink or replacement of the last verified identity. A deletion request is separate and requires reauthentication. Acceptance freezes account writes and revokes sessions and access material under P-DATA. |

**Ordering.** For mutations, check ownership, session validity, staff grant revision and deletion state at the authorization point inside the transaction, after taking the relevant locks or using equivalent conditional writes. Use the current server clock and hold the serialization boundary through commit. Revocation, privilege changes and deletion acquire the same boundary as affected writes. A committed revocation first means the write fails with no effects. A write that commits first is auditable, and subsequent use is denied. A process cannot rely on a check made before it waited for a lock. Scope and revocation checks also apply before dispatching a deferred action that still needs authority. Abort on uncertain authorization state. Audit the actor, action, reason, timestamp and outcome with minimized fields.

## ID-03 · Permissions

Enforce resource ownership and explicit grants on the Core for every request. Default to denial. Staff grants identify actor, operation, case or resource scope, approver, expiry, revision and revocation state. Issue grants with an authorized second person and record the reason. No self-grant, self-approval, impersonation, broad customer data export or raw proof access. Access to staff functions requires a separate staff session with strong multifactor authentication. Additional approvals for financial or entitlement actions follow the relevant contract.

| Operation | Customer | Support | Admin |
|---|---|---|---|
| Read profile, entitlement and registered devices | Own resources | Redacted view for assigned case and active read grant | Redacted view with explicit scope |
| Read or rotate access material | Own resource, fresh reauthentication for the sensitive operation | Deny | Deny |
| Revoke sessions or request deletion | Own account and required reauthentication | Limited case status and escalation | No customer impersonation or identity reset |
| Suspend or revoke entitlement or manage grants | Deny | Deny | Separate operation grant, fresh staff reauthentication, scope, reason and audit |
| Cross-account exports, raw proofs or direct database reads | Deny | Deny | Deny via product surfaces |

## ID-04 · Proposed windows and limits

Use server UTC and reject at the specified deadline. Limits apply across workers. Expire replay digests and counters when they are no longer needed under the approved P-DATA policy. These are proposed starting values for founder review and synthetic testing.

| Control | Proposed bound | Rationale |
|---|---|---|
| Mini App signed proof and exchange nonce | Proof age strictly below 2 min, up to 30 s future skew. Nonce and pre-session expire after 2 min. Keep the proof digest until no accepted clock can use that proof again (at least through `auth_date + 2 min + 30 s`). | Limits exposure while allowing normal device/clock delays. A fresh nonce never resets proof age. |
| Cabinet challenge and browser binding | 5 min from creation, approval and redemption within the same window. Consume each handle, approval and redemption at most once. | Allows switching to Telegram and back without a second usable session. |
| Customer session | 30 min idle, 12 h absolute. | Allows active use and bounds exposure of unattended devices. |
| Staff session and grants | 10 min idle, 4 h absolute for sessions. Support case grants at most 4 h, admin operation grants at most 8 h. Session expiry and grant expiry are enforced independently. | Reduces exposure of privileged actions. Renewing scope requires a new approved grant. |
| Reauthentication | Complete fresh approval within its proof/challenge deadline. Operation proof expires 5 min after verification, or earlier if the bound session or grant expires. | Binds intent to one recent operation. |
| Unauthenticated starts and failed proof submissions | Each limited to 5 per rolling 10 min per browser pre-session, and 30 per rolling 10 min per trusted ingress network bucket. Use expiring minimized counters. | Limits guessing and churn even if cookies are reset. Avoid a permanent shared-network block. |
| Verified subject and challenge | At most 5 exchanges or approval attempts per rolling 10 min per verified subject, and at most 5 failed code entries and 5 failed finalizations per challenge. Exhaustion invalidates the challenge. Poll at most 12 times per rolling minute per bound browser/challenge. | Restricts abuse without trusting an unauthenticated claim about another subject. |
| Sensitive operations | At most 5 reauthentication starts per rolling 10 min per authenticated subject and 5 privileged mutation attempts per session per rolling minute. Also enforce the operation scope. | Limits abuse of an active session without giving extra authority. |

When several limits apply, enforce all and use the longest current wait. Counters are atomic and only the trusted perimeter sets network identity. No raw IP or persistent device fingerprint is required for these counters. Rate-limit responses never reveal whether a subject exists. If replay, rate limit or authorization storage is unavailable, fail closed.

## ID-05 · Errors and P-DATA alignment

Use `{"code":"…","request_id":"…"}` with an opaque request ID and optional `Retry-After` on 429. Invalid, expired, replayed or revoked authentication returns `401 unauthenticated`. A missing or foreign browser challenge returns indistinguishable `404 not_found`. A bound challenge's pending or denied state appears only in the read-only status result. A finalization while pending returns `409 challenge_pending`, without extending the challenge. A bound denied, expired or consumed challenge returns `401 unauthenticated` on finalization. Authenticated requests for missing or foreign owned resources use the same `404 not_found`. Missing scope or CSRF proof yields `403 forbidden`; a permitted role without fresh operation proof receives `403 reauthentication_required`. Verify before giving `409 link_conflict` and never disclose the other account. Last identity unlink is `409 last_identity_required` for the authenticated owner. Use `429 rate_limited` for bounded abuse limits and `503 unavailable` if the Core cannot verify or durably complete the decision. Failed exchanges and forbidden mutations have no account or access side effects.

Retain only the verified subject and minimum binding/verifier, expiry, revision and redacted audit data. Discard raw `initData`, cookies, bot payloads, handles and operation proofs after validation. Never expose them in telemetry, URLs under Core control, logs, support or exports. The short-lived Telegram handle is limited to the Telegram entry point and excluded from diagnostics. Verify reauthentication for deletion before freezing access. A pending deletion or applicable restore marker blocks sign-in and re-registration. After revocation, old sessions, proofs and request IDs cannot fetch deletion status or reopen the account. A post-revocation notification or status channel needs separate P-DATA approval. Retention, processor review, lawful exceptions and restore controls remain governed by P-DATA. [P-DATA](P-DATA.md)

## Founder decisions and test mapping

| Decision for explicit acceptance | Proposed launch choice |
|---|---|
| ID-D1 · Identity exchanges | One account per subject. Server-verified Mini App proof and separate browser-bound private bot confirmation for the cabinet. |
| ID-D2 · Recovery and deletion | No recovery without verified original access and no self-unlink of the final identity. Account deletion freezes access and revokes all affected sessions. |
| ID-D3 · Session and access policy | Opaque revocable sessions, deny-by-default grants, two-person staff grant approval, and the bounds and write ordering above. Endorse or revise these values explicitly. |

| Future synthetic test | Expected behavior |
|---|---|
| ID-T1 → ID-01/04 | Modified, unsigned, wrong-bot, stale, future-dated or wrong-surface Mini App proof is rejected. Concurrent and re-encoded replay across nonces or purposes yields one successful exchange. Concurrent independent proofs resolve to one account. |
| ID-T2 → ID-01/05 | Cabinet challenge swap, forwarded handle, wrong browser/subject, missing or incorrect pairing code, denial, expiry and double finalization yield no foreign or duplicate session. Polling is read-only and reveals no identity. |
| ID-T3 → ID-02/04 | Exact idle/absolute/reauthentication boundaries reject use. Session fixation, old token after rotation, stale CSRF, wrong Origin, changed operation and consumed reauthentication all fail. |
| ID-T4 → ID-02/03/05 | Cross-account access, ungranted staff operation, scope escalation, self-grant, unsupported recovery and self-unlink of last identity fail. Missing and foreign resources match externally. |
| ID-T5 → ID-02/03/05 | Race a scoped mutation against revocation, grant expiry, account deletion and scope narrowing. A revocation committed first denies the write. Successful earlier writes are audited. Deletion blocks sign-in and re-registration, including after a restore. |
| ID-T6 → ID-04/05 | Concurrent attempts cannot exceed configured limits. Spoofed ingress identity and unauthenticated subject hints do not bypass limits or lock another account. Store or verifier failure denies access and logs/exports omit raw proof and session data. |

Record the founder's decision on ID-D1–D3 against this version after technical review. Product tests ID-T1–T6 and authorization code remain pending.
