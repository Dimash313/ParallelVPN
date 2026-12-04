# Roadmap and gates

Proposed phase owners require founder assignment. Evidence and sign-off follow AGENTS.md. G01 acceptance is distinct from founder merge authorization. Verify active main protection before first merge; actual CI check names become required only after CI exists.

| Gate | Owner | Measurable exit evidence |
|---|---|---|
| G01 Product Foundation | CTO | Nine documents reviewed, decision register and normative gate mapping complete, HIGH/MEDIUM audit findings resolved, exact-HEAD independent verdict and founder scope acceptance recorded. Separately verify main protection and founder merge authorization. Runtime tests N/A. |
| G02 Visual Foundation | Design + Frontend | Brand source/rights/checksums verified, responsive prototypes reviewed, P-UX matrix for themes/RTL/locales/accessibility/motion tested, low-end budget approved and measured; founder visual approval. |
| G03 Engineering Foundation | CTO + Backend + Frontend | Reproducible synthetic setup, locked dependencies, build/lint/test CI passing exact candidate, least privilege and secret scanning, actual required checks configured and verified. |
| G04 Backend | Backend | P-ID/P-LIFE reviewed before affected implementation; P-DATA reviewed before real collection. Migration/rollback and synthetic authorization, state, quota, concurrency tests pass. |
| G05 Provider integration | Backend | License/capability review; supported/unsupported facts documented; adapter outage/reconciliation contract tests pass; separately approved staging verification before release. |
| G06 Telegram & Web | Frontend + Design | P01–P05 synthetic end-to-end flows and fallback/error cases pass; reviewed P08 link capture and advertising/referral separation preserve onboarding; UI/theme/locale/accessibility matrix verified. |
| G07 Commerce & Growth | CTO + Backend | P-PAY and P-ACQ approved before affected implementation; synthetic ledger/replay/refund/reconciliation tests pass; P08 campaign/attribution/budget and authoritative cohort analytics tests pass; pricing, lawful operator, payment and refund terms approved before actual commerce. |
| G08 Administration | Backend + Frontend | P06 and P08 role matrices and negative authorization tests pass; owner campaign controls, assigned partner aggregate-only portal, support/reconciliation/audit trail demonstrated with synthetic data. |
| G09 Operational readiness | CTO + Backend | Approved staging, capacity/cost decisions, named monitoring/alert/incident owners, incident drill, tested restore/rollback, privacy/legal review, documented provider limitations/support readiness; Acquisition privacy/retention, restore and reconciliation, authorized operator and capacity/staging evidence; mandatory gates satisfied. |
| G10 Commercial launch | Founder | Exact candidate independent audit PASS, mandatory G01–G09 evidence including P08 Acquisition ACQ-01–05, eligible lawful operator, verified user-facing claims and explicit release approval. Native clients deferred. |

G01 may leave detailed identity, lifecycle, commerce/privacy policies, asset provenance, pricing, provider and operational decisions open only behind assigned blocking gates in STATE.md. No implementation before relevant authorization and contract acceptance. Failed or unrun mandatory tests block the relevant gate; exceptions and material re-review follow AGENTS.md. Parallel work only after accepted contracts and assigned ownership.

## Acquisition dependency track (P08)
[Founder decision #117](https://github.com/Dimash313/ParallelVPN/issues/117): required before G10. After cycle 039, prepare P-ACQ candidate and explicit acceptance matrix, without changing existing contract versions silently. Reviewed P-ID shared boundary first; isolated synthetic campaign/attribution model after relevant approval; G06 link ingress and preserved customer/referral paths; G07 verified trial/ledger events and acquisition accounting/metrics; G08 separate scoped partner and owner views; G09 privacy/legal, authorized operator, staging, restore and reconciliation; G10 exact candidate independent PASS. All ACQ-01–05 requirements must pass; no actual collection, advertising spend or payout until applicable policy and authorization. PR #114 is merged at `53f4b663067bbf7130a3554835eb66d386aab653`; the Acquisition documentation awaits scoped review. This is roadmap only, no new implementation assignment.

## Parallel Core strategic track

The [Parallel Core strategy](PARALLEL-CORE.md#roadmap-and-phase-evidence) records the founder's D16 directional ranges, prerequisites and exit evidence. The main foundation remains the priority through the 054–100 range. The I1 then L1 sequence, P08 and existing gates continue to govern the product plan. Further work requires explicit scope and applicable approvals.
