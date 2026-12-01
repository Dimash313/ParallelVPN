# P-DATA · Data inventory, retention and deletion

Candidate **v0.1**, pending CTO and Backend technical review and founder acceptance before real collection. Covers D08 and the P-DATA gates in [Architecture](../ARCHITECTURE.md), [Security](../SECURITY.md) and [Roadmap](../ROADMAP.md). Processor selection, jurisdiction, approved durations, responsible individuals and actual processor deletion capabilities are open. Role names below identify proposed responsibilities, not assigned people.

**DATA-01 · Proposed data inventory.** Before collection, approve each field, its lawful purpose, processor, access, trigger, duration and accountable owner. Core operates its own records. Telegram and a future VPN provider must each be assessed for data responsibility, deletion support and limits. No browsing history, DNS queries, traffic contents, activity destinations or full chat transcripts are in scope.

| Fields / proposed store | Purpose and processor boundary | Access and accountable owner | Retention trigger to approve |
|---|---|---|---|
| Opaque Core account ID, verified Telegram subject, linking state, locale/preferences | Identity and preferences in Core. Telegram supplies verified subject, not a profile copy. | Owner, identity service and redacted authorized support. Backend identity owner. | Until unlink/delete plus any separately justified minimal exception. |
| Session ID or token verifier, expiry, revocation, proof nonce digest | Session and single-use proof in Core. Discard raw proof after validation; never persist raw cookies or bearer tokens. | Identity service; owner sees redacted session list. Backend security owner. | Expiry/revocation plus minimum justified replay window. |
| Grant ID, policy/version, state, expiry, quota totals, usage timestamps/status, provider map and minimal registered-device ID | Core entitlement management; future provider supplies attested observations and owns its network records. | Owner and narrowly scoped operations/support; separate provider adapter access. Backend lifecycle owner. | Period/account closure or deletion plus approved reconciliation window. |
| Subscription URL/token or provider secret if later required | Separate encrypted access-material store. Only approved adapter and owner-specific retrieval path. | Scoped service access and owner where required. Backend security owner. | Rotate/revoke at grant end, deletion or exposure, then purge per approved policy. |
| Opaque request/case ID, event/action, actor reference, reason code, time, outcome, redacted diagnostics | Core audit and support. No payload dumps, raw IP logging by default or link-bearing URLs. Any log/support vendor needs separate review. | Scoped audit/support access; no general customer search. Security and support owners. | Case close or event age under approved security/support window. |
| Deletion request ID, minimal subject/restore marker, step states, expiry and exception basis | Track erasure, retries and restore suppression in Core and backup controls. | Privacy operator and restore service with scoped grants. Privacy/operations owner. | Completion plus approved evidence/restore horizon, then purge; lawful holds must expire or be renewed with recorded authority. |

Commerce records require separate P-PAY and legal review. They are excluded from this candidate inventory for collection.

**DATA-02 · Redaction and access.** Allowlist log and analytics fields. Strip query strings, cookies and authorization headers, and reject raw proof, raw provider credentials, subscription URLs, traffic data and fixture secrets from logs, analytics, support, exports and CI artifacts. Diagnostic exception handlers use codes and opaque request IDs. Apply P-ID permissions to exports, deletion status and support records. Encrypt transport and backups when real systems are separately approved. Access and redaction must cover both success and error paths.

**DATA-03 · Deletion state and verification.** Verify ownership and reauthenticate the request. Persist a request ID and state before scheduling work. Revoke active sessions and access material, freeze further writes for the subject, clear or irreversibly anonymize active Core stores and derived indexes/caches, and request corresponding processor removal. Track each processor's confirmation or documented limitation. Apply reviewed hold and backup rules before claiming completion. Use a minimal restore-suppression record for the approved period: restore into isolation and replay deletion markers before restored data can serve requests. Verify expiry of older backups. Record verifiable outcomes with the minimum evidence needed and notify the user through a reviewed channel that avoids re-creating deleted account data.

| State | Meaning and candidate outcome |
|---|---|
| `requested` | Authenticated request recorded. Duplicate same request returns the same ID and status. |
| `in_progress` | Access revoked and erasure/verification running, with writes blocked. A retry resumes per-store steps idempotently. |
| `pending_processor` / `pending_backup_expiry` | Core progress recorded. Dependent confirmation or expiry/restore controls still pending. Do not report full completion. |
| `restricted_exception` | Approved lawful exception limits deletion. Isolate access, record purpose/authority, disclose permitted limits and review date. |
| `failed` | Step failed. Preserve progress, expose retry/escalation status and record redacted evidence. |
| `completed` | Required active-store, processor and backup outcomes verified against approved policy. Minimum evidence and notification outcome recorded. |

Use P-ID error envelope. Unauthorized callers get `401` or concealed `404` for inaccessible requests. Invalid transition or inconsistent replay returns `409 state_conflict`. Use `503 unavailable` for failure to durably accept a request; a recorded asynchronous failure remains visible through its state. Do not expose processor internals or another subject's data.

| Open decision | Alternatives to review |
|---|---|
| DATA-D1 · Durations | Compare event-based windows with justified fixed durations per field. Decide short session/replay horizon, support/audit windows, backup expiry and evidence horizon after privacy and operations review. No durations selected. |
| DATA-D2 · Deletion limits | Compare active-store deletion with irreversible anonymization where justified. Decide processor contract/verification, backup expiry with restore suppression versus granular erasure where supported, documented exceptions and review schedule. Do not promise unavailable processor outcomes. |
| DATA-D3 · Notification and ownership | Compare in-session request receipt plus scoped status retrieval with a separately verified notification channel. Name privacy/operations owner, processors and responsible reviewer before collecting data. |

| Future synthetic test | Required expected result |
|---|---|
| DATA-T1 → DATA-01/02 | Inject sentinel proofs/tokens/URLs into success and failure paths. Logs, analytics, exports and support artifacts contain no raw sentinel or prohibited activity data. |
| DATA-T2 → DATA-02/03 | Foreign request and export access fail. Deletion replay is idempotent, writes remain blocked, active stores and caches no longer contain the subject. |
| DATA-T3 → DATA-03 | Failure or missing processor confirmation preserves non-complete status and retries only unfinished steps. Lawful hold has restricted access and review/expiry. |
| DATA-T4 → DATA-03 | A synthetic restore cannot reintroduce deleted subjects to service. Backup expiry, processor limitations, completion evidence and notification satisfy the approved policy. |
