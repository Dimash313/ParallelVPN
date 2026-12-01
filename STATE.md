# Project state

Date: 2026-12-01
Cycle: PARALLEL-ENGINEERING-001 (Issue #3)
Phase: G03 synthetic engineering foundation — Draft PR preparation; acceptance pending

## Verified repository evidence
- [PR #1](https://github.com/Dimash313/ParallelVPN/pull/1), original audited HEAD 51b0a38d38e3625d3ec0bbc263147043284903f0, main 298c420bfb272458f8cf8f0de52c028087fa9411.
- [AUD-001–009 report](https://github.com/Dimash313/ParallelVPN/issues/2#issuecomment-7311104065): CHANGES REQUIRED, six HIGH, two MEDIUM, one LOW.
- [Ruleset #28473082](https://github.com/Dimash313/ParallelVPN/rules/28473082) read through GitHub API: active, default branch, no bypass actors, deletion/force-push restriction, linear history, PR-only squash, conversation resolution, zero mandatory approvals; main reports protected. Recheck before merge. No CI check names yet.
- Issue [#3](https://github.com/Dimash313/ParallelVPN/issues/3) explicitly authorizes the G03 engineering scope from main `80bd5d95165a119f6cbd4f19de89de3a247f676e`. It does not resolve the historical audit or authorize production work.
- Added Python API/bot/worker packages, TypeScript local tooling, locked dependencies with license/provenance inventory, tests/builds and a least-privilege GitHub Actions workflow. Setup and limits: [ENGINEERING.md](ENGINEERING.md). Exact candidate SHA, final check results and run URLs are recorded in the Draft PR; no exact-head CI or audit PASS is asserted by this state entry.
- No design/motion package or prototype changes, live data, brand source import, production service, real provider or payment integration.

## Decision register
Founder is decision authority; listed workstream owners are proposed accountable roles until assigned. Conversation approval of brand/product direction is recorded here, not proof of approval of detailed requirements. Detailed scope acceptance requires founder review on PR.

| ID | Decision / status | Owner | Evidence or blocking gate |
|---|---|---|---|
| D01 | Confirmed: ParallelVPN, Telegram-first direction, website/cabinet/connect page | Founder | Prior project conversation; G01 scope record |
| D02 | Confirmed: two diagonal bars concept, monochrome, dark bot art, Light/Dark/Auto, motion, RU/EN/AR | Founder | Prior brand/design conversation; G02 assets/visuals |
| D03 | Proposed: P01–P07 detailed launch scope and workstream split | CTO | Founder PR acceptance before G01 |
| D04 | G03 implementation selects Python 3.12, FastAPI/aiogram and Node 24/TypeScript for synthetic scaffolding; broader architecture remains proposed | CTO | Issue #3 authorization; pinned versions and provenance in ENGINEERING.md and lockfiles; exact-head review/acceptance pending |
| D05 | Open: identity/recovery/session/role contract P-ID | CTO + Backend | Approved before G04 affected implementation |
| D06 | Open: state machine, trial, traffic/device policy P-LIFE | CTO + Backend | Approved before G04 affected implementation; provider capability G05 |
| D07 | Open: pricing, promo/referral, commerce policy P-PAY, refund/renewal terms | CTO + Backend | Policy before G07 affected implementation; terms before live commerce |
| D08 | Open: privacy inventory, retention, deletion P-DATA | CTO + Backend | Reviewed before real data collection; G04/G09 |
| D09 | Open: asset provenance/license, UI tokens, motion budget, localization matrix P-UX | Design + Frontend | G02 |
| D10 | Open: provider/license, deployment topology, hosting/domains/costs | CTO + Backend | G05/G09, separate approval before provisioning |
| D11 | Open: jurisdiction, operator eligibility, provider/Telegram payment rules | Founder + CTO | G07/G09 before actual funds or production |
| D12 | Dependency license/provenance inventory recorded for G03; project license still open | CTO + Founder | DEPENDENCIES.json and hash-verified legacy wheel license evidence; no package publication or open-source license grant; founder selects project license |
| D13 | Open: monitoring, incident/restore/rollback owners | CTO + Backend | G09 |

## Audit disposition requested
- [Second audit](https://github.com/Dimash313/ParallelVPN/issues/2#issuecomment-7311310869): AUD-001–008 partially addressed; AUD-009 accepted deferral. Previous commit did not contain the claimed normative additions. This cycle explicitly targets PRODUCT, ARCHITECTURE, DESIGN, MOTION, SECURITY and ROADMAP; verify actual committed content before reporting. No claim of audit PASS.
AUD-001: pre-merge protection gate clarified and current evidence recorded. AUD-002: decision register and phase exit criteria. AUD-003–006: mandatory contract and privacy/commerce negative-test gates. AUD-007: Visual acceptance matrix and motion budget requirements. AUD-008: sign-off/evidence/exception rules. AUD-009: concept versus provenance distinction, verification assigned to G02. These are proposed corrections, not an audit PASS.

## Next actions
1. Finish actual GitHub Actions evidence for the engineering Draft PR at its exact HEAD; independently review that candidate. Historical foundation findings and formal reviewer independence remain unresolved; no self-review is an independent audit.
2. Owner configures and verifies required checks **Engineering checks** and **Secret scan** after those real jobs exist. Until then, G03 is not accepted. No ruleset changes are performed by this workstream.
3. Founder records scope acceptance separately from merge authorization; recheck the main protection gate immediately before any future founder merge. This task creates one Draft PR and does not merge it.
4. G02 retains visual ownership. P-ID/P-LIFE/P-PAY/P-DATA, production/provider/commerce and operational gates remain open; no affected implementation is authorized here.
