# Security, privacy and release gates

## Threats
Account impersonation, replay, broken object-level authorization, leaked credentials/subscription tokens, billing fraud, provider drift, malicious public contributions, dependency compromise, abusive administration and data loss.

## Controls
- Verify Telegram-signed identity on server; validate age/freshness of auth data; secure session lifecycle, CSRF as applicable and rate limits.
- Enforce per-resource authorization on every API request. Restrict admin roles, require strong authentication and auditable actions.
- Treat access links as secrets: minimize exposure, redact logs, support revocation, never embed production links in public artifacts.
- Separate credentials per environment; rotate on exposure; secret scanning and least privilege. No secrets in public PRs or CI logs; untrusted PRs receive no secrets.
- Verify payment authenticity server-side; idempotent ledger and entitlement updates, replay controls, refunds and reconciliation.
- Collect only necessary account and operational metadata; do not record browsing activity. Publish accurate retention/deletion practices and disclose actual limitations.
- Encrypt transport, protect databases and backups, test restoration. Dependency review, pinned Actions and vulnerability reporting.
- Review provider/client provenance, licenses and documented capabilities. Do not claim anonymity, absolute privacy, guaranteed access or security without evidence.

## Commercial gate
Confirm applicable laws, service terms, provider permissions and authorized operator eligibility before accepting funds or provisioning production. Verify current Telegram digital-goods payment rules and provider contractual requirements. No bypass of payment identity/age checks. Publish clear pricing, renewal/refund terms, privacy policy and support channel. Do not collect payment data directly unless appropriately authorized and compliant.

Launch requires documented threat model, passing relevant tests, independent audit of exact release candidate, incident response/rollback, restore rehearsal, and founder approval. Development uses synthetic data only.
