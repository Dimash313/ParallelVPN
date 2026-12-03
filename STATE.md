# Project state

Date: 2026-12-02
Cycle: PARALLEL-SUBSCRIPTION-001-SYNC (Issue #28)
Phase: G01, G03 and the scoped visual prototype integrated on main. P02 synthetic scenarios in review.

## Verified repository evidence

- G01 [final technical PASS](https://github.com/Dimash313/ParallelVPN/issues/2#issuecomment-7311540618) covered candidate `dcbff0a304da68a363946c2c83f46db0793aedf2`. Earlier candidates retain their historical CHANGES REQUIRED verdicts. [PR #1](https://github.com/Dimash313/ParallelVPN/pull/1) was squash-merged at `80bd5d95165a119f6cbd4f19de89de3a247f676e` on 2026-12-01 at 12:53 UTC.
- G03 [technical PASS](https://github.com/Dimash313/ParallelVPN/issues/7#issuecomment-7314239308) covered `12c2a8384c0a55735abf0a5bb163de0b295b66d8`. [Exact-head CI](https://github.com/Dimash313/ParallelVPN/actions/runs/46663497331) passed **Engineering checks** and **Secret scan**. [PR #5](https://github.com/Dimash313/ParallelVPN/pull/5) was squash-merged at `8296ba4e1cadb610d8605dbdaa5a4b53855b885e` on 2026-12-01 at 17:28 UTC. The synthetic Python API/bot/worker, TypeScript loopback tools, locks, provenance inventory and workflow are documented in [ENGINEERING.md](ENGINEERING.md).
- The visual branch also incorporates [PR #9](https://github.com/Dimash313/ParallelVPN/pull/9) from main commit `5344ba446bad2428c480a1059aad2f1e8947ef0e`. The draft Core contracts and synthetic PostgreSQL checks are inherited from main. Approval of the contracts remains a separate gate.
- Main commit `6d5016b642586aa4d2392939b51bab2141881a7f` includes [PR #12](https://github.com/Dimash313/ParallelVPN/pull/12), the offline edit-first bot delivery work. This integration evidence is separate from G02.
- The [BOT2-01 candidate](https://github.com/Dimash313/ParallelVPN/issues/84) adds bounded delivery and reconciliation in the offline bot harness. Its [rate-limit follow-up](https://github.com/Dimash313/ParallelVPN/issues/88#issuecomment-7356604442) covers matching late `RetryAfter` responses, the monotonic cooldown boundary and invalid rejection evidence in the fixture tests. Live transport and durable session reconciliation remain outside this scope.
- Synchronized with main `2fe817af23308e59d723c9df275f2b57c4cd866e`, the merge of [PR #16](https://github.com/Dimash313/ParallelVPN/pull/16). Its draft P-PAY contract and synthetic billing adapter registry are inherited from main.
- The integration base `35dc3a931f92c3f2be0e420930c9cc9c63f76043` includes [PR #19](https://github.com/Dimash313/ParallelVPN/pull/19). The P-ID v0.2 candidate, disposable PostgreSQL safeguards and related tests match main.
- [PR #6](https://github.com/Dimash313/ParallelVPN/pull/6) was squash-merged at `e73e176c394ab73e4f2f52734f992cec5a435666` after the [targeted integration PASS](https://github.com/Dimash313/ParallelVPN/issues/22#issuecomment-7323645384) at `7df6ccc031bb12a3f5a1d4e7537f59e22d430694`. The merge establishes scoped integration. Full G02 acceptance remains open.
- [PR #25](https://github.com/Dimash313/ParallelVPN/pull/25) merged at `488fed9bff1ff85ef44bad0149f112475f8336d2`, adding the P-ID v0.3 candidate and acceptance matrix.
- [PR #31](https://github.com/Dimash313/ParallelVPN/pull/31) merged at `c4279a3b79d584bf4030ec3a25d7d0ce1637bb28` on 2026-12-02 at 02:44 UTC. PR #27 inherits the P-ID v0.4 candidate, test plan and identity fixture tests from that main revision. The Mini App preview and shared visual packages match the button revision at `30a1b7ebe7feebe77228debe5a96d5c430da765a`. [Synchronization assignment](https://github.com/Dimash313/ParallelVPN/issues/28#issuecomment-7333111309)
- [Ruleset #28473082](https://github.com/Dimash313/ParallelVPN/rules/28473082) was checked via GitHub API during synchronization. Active on the default branch. No bypass actors, deletion and force-push restrictions, linear history, squash-only PRs, and conversation resolution. GitHub Actions contexts **Engineering checks** and **Secret scan** are required. Strict up-to-date enforcement is false, and the required approving review count is zero. Exact-head re-review and founder authorization remain process gates.
- The G01 and G03 technical verdicts record their same-account review limitation. GitHub merge events establish integration. Independent reviewer identity and separately recorded acceptance remain governance evidence to confirm.

## Decision register
Founder is decision authority; listed workstream owners are proposed accountable roles until assigned. Conversation approval of brand/product direction is recorded here, not proof of approval of detailed requirements. Detailed scope acceptance requires founder review on PR.

| ID | Decision / status | Owner | Evidence or blocking gate |
|---|---|---|---|
| D01 | Confirmed: ParallelVPN, Telegram-first direction, website/cabinet/connect page | Founder | Prior project conversation; G01 scope record |
| D02 | Confirmed: two diagonal bars concept, monochrome, dark bot art, Light/Dark/Auto, motion, RU/EN/AR | Founder | Prior brand/design conversation; G02 assets/visuals |
| D03 | Proposed: P01–P07 detailed launch scope and workstream split | CTO | Detailed launch scope still awaits founder approval |
| D04 | G03 implementation selects Python 3.12, FastAPI/aiogram and Node 24/TypeScript for synthetic scaffolding; broader architecture remains proposed | CTO | Issue #3 authorization; pinned versions and provenance in ENGINEERING.md and lockfiles; exact-head technical review and merge recorded above |
| D05 | Open: identity/recovery/session/role contract P-ID | CTO + Backend | Approved before G04 affected implementation |
| D06 | Open: state machine, trial, traffic/device policy P-LIFE | CTO + Backend | Approved before G04 affected implementation; provider capability G05 |
| D07 | Open: pricing, promo/referral, commerce policy P-PAY, refund/renewal terms | CTO + Backend | Policy before G07 affected implementation; terms before live commerce |
| D08 | Open: privacy inventory, retention, deletion P-DATA | CTO + Backend | Reviewed before real data collection; G04/G09 |
| D09 | Open: asset provenance/license, UI tokens, motion budget, localization matrix P-UX | Design + Frontend | G02 |
| D10 | Open: provider/license, deployment topology, hosting/domains/costs | CTO + Backend | G05/G09, separate approval before provisioning |
| D11 | Open: jurisdiction, operator eligibility, provider/Telegram payment rules | Founder + CTO | G07/G09 before actual funds or production |
| D12 | Dependency license/provenance inventory recorded for G03; project license still open | CTO + Founder | DEPENDENCIES.json and hash-verified legacy wheel license evidence; no package publication or open-source license grant; founder selects project license |
| D13 | Open: monitoring, incident/restore/rollback owners | CTO + Backend | G09 |
| D14 | Confirmed direction for one configurable subscription with initial 30/90/180/360-day options and 1–10 device slots | Founder | [Issue #28](https://github.com/Dimash313/ParallelVPN/issues/28). Prices, currency, allowances, discounts and lifecycle rules await contract acceptance |

## G02 · PARALLEL-VISUAL-001 and PARALLEL-VISUAL-002

[PR #6](https://github.com/Dimash313/ParallelVPN/pull/6) adds the isolated
Mini App prototype and visual packages. Its original candidate
`3240d34d746c1496e7a79b735bbe55eaffd3a149` received
[VIS-01–05](https://github.com/Dimash313/ParallelVPN/issues/7#issuecomment-7314239308).
The [CTO assignment](https://github.com/Dimash313/ParallelVPN/issues/4#issuecomment-7319382429)
authorizes synchronization with the engineering main and updates within the
existing draft. The requester confirmed logo publication in this repository.
See [branding](packages/branding/README.md) for source and asset checksums and
[prototype evidence](design/preview/evidence/README.md) for browser checks and
review materials.

The [Issue #15 technical audit](https://github.com/Dimash313/ParallelVPN/issues/15#issuecomment-7320734844)
recorded PASS for the synthetic prototype at `b0b38c2fb4bb31cb188f38ab1d09985c12ae3da4`.
That verdict applies to the reviewed revision. Under the next
[CTO assignment](https://github.com/Dimash313/ParallelVPN/issues/4#issuecomment-7321773402),
the existing PR adds a personal demo invitation link, separate promo entry,
and a bounded fallback renderer. Exact-HEAD CI and repeat review apply to
the revised candidate. Source ZIP integrity and all six tracked logo files
were checked again against the original task attachment. The recorded
publication permission and independent access limitations are in [branding](packages/branding/README.md).

The [Issue #21 audit](https://github.com/Dimash313/ParallelVPN/issues/21#issuecomment-7322795320)
recorded a scoped technical PASS at `6755076f5154af1e43c5c6ff3798fb60b6a55c05`.
Under the [integration assignment](https://github.com/Dimash313/ParallelVPN/issues/4#issuecomment-7322932843),
the merge preserves the preview, visual packages and Visual workflow byte-for-byte
at that revision. The synchronized head requires a narrow independent
integration review and its own Engineering, Secret scan and Visual CI evidence.

Representative Android Chrome and Telegram WebView measurements, approval of
performance budgets, complete manual accessibility validation, independent
exact-head review and founder visual approval remain open for G02.

## Next actions

1. Review the consolidated P02 candidate in [PR #27](https://github.com/Dimash313/ParallelVPN/pull/27)
   against [Issue #24](https://github.com/Dimash313/ParallelVPN/issues/24) and the
   [builder assignment](https://github.com/Dimash313/ParallelVPN/issues/28#issuecomment-7324881525),
   including the [fixed device buttons revision](https://github.com/Dimash313/ParallelVPN/issues/28#issuecomment-7332886601).
   The [preview README](design/preview/README.md) describes the synthetic quote interface and development entry.
2. Recheck the live main ruleset before any founder-authorized merge and
   verify the current required-check results.
3. P-ID, P-LIFE, P-PAY, P-DATA, provider, production, commerce and operational
   gates remain open.
