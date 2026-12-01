# Roadmap and gates

Proposed phase owners require founder assignment. Evidence and sign-off follow AGENTS.md. G01 acceptance is distinct from founder merge authorization. Verify active main protection before first merge; actual CI check names become required only after CI exists.

| Gate | Owner | Measurable exit evidence |
|---|---|---|
| G01 Product Foundation | CTO | Nine documents reviewed, decision register and normative gate mapping complete, HIGH/MEDIUM audit findings resolved, exact-HEAD independent verdict and founder scope acceptance recorded. Separately verify main protection and founder merge authorization. Runtime tests N/A. |
| G02 Visual Foundation | Design + Frontend | Brand source/rights/checksums verified, responsive prototypes reviewed, P-UX matrix for themes/RTL/locales/accessibility/motion tested, low-end budget approved and measured; founder visual approval. |
| G03 Engineering Foundation | CTO + Backend + Frontend | Reproducible synthetic setup, locked dependencies, build/lint/test CI passing exact candidate, least privilege and secret scanning, actual required checks configured and verified. |
| G04 Backend | Backend | P-ID/P-LIFE reviewed before affected implementation; P-DATA reviewed before real collection. Migration/rollback and synthetic authorization, state, quota, concurrency tests pass. |
| G05 Provider integration | Backend | License/capability review; supported/unsupported facts documented; adapter outage/reconciliation contract tests pass; separately approved staging verification before release. |
| G06 Telegram & Web | Frontend + Design | P01–P05 synthetic end-to-end flows and fallback/error cases pass; UI/theme/locale/accessibility matrix verified. |
| G07 Commerce & Growth | CTO + Backend | P-PAY approved before affected implementation; synthetic ledger/replay/refund/reconciliation tests pass; pricing, lawful operator, payment and refund terms approved before actual commerce. |
| G08 Administration | Backend + Frontend | P06 role matrix and negative authorization tests pass, support/reconciliation/audit trail demonstrated with synthetic data. |
| G09 Operational readiness | CTO + Backend | Approved staging, capacity/cost decisions, named monitoring/alert/incident owners, incident drill, tested restore/rollback, privacy/legal review, documented provider limitations/support readiness; mandatory gates satisfied. |
| G10 Commercial launch | Founder | Exact candidate independent audit PASS, mandatory G01–G09 evidence, eligible lawful operator, verified user-facing claims and explicit release approval. Native clients deferred. |

G01 may leave detailed identity, lifecycle, commerce/privacy policies, asset provenance, pricing, provider and operational decisions open only behind assigned blocking gates in STATE.md. No implementation before relevant authorization and contract acceptance. Failed or unrun mandatory tests block the relevant gate; exceptions and material re-review follow AGENTS.md. Parallel work only after accepted contracts and assigned ownership.
