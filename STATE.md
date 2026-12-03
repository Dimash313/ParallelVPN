# Project state

**Checkpoint** 2026-12-03 UTC, after engineering cycle 033.

**Main** `4de55507a6735ced16706141b937a7a1e67055b2`, the merge of #98.

**Scope** G01 and G03 foundations, offline product previews and isolated Core test infrastructure are integrated. Identity I1 remains blocked. [Assignment #100](https://github.com/Dimash313/ParallelVPN/issues/100) · [PR #98](https://github.com/Dimash313/ParallelVPN/pull/98)

## CI at the checkpoint

Both the audited #98 candidate and its merged `main` commit passed **274 mandatory tests**. The counts below were verified from the original job logs, with each run checking out its recorded SHA.

| Revision | Engineering checks | Secret scan |
|---|---|---|
| #98 candidate `7d4fc36c953a1ddd85b52e54b21f3ff65e958f59` | 274 passed. [Original log](https://github.com/Dimash313/ParallelVPN/actions/runs/47074697930/job/144142775868) | 32 commits scanned, zero leaks. [Original log](https://github.com/Dimash313/ParallelVPN/actions/runs/47074697930/job/144142776444) |
| Merged `main` `4de55507a6735ced16706141b937a7a1e67055b2` | 274 passed in the push run. [Original log](https://github.com/Dimash313/ParallelVPN/actions/runs/47077868699/job/144153738726) | 32 commits scanned, zero leaks. [Original log](https://github.com/Dimash313/ParallelVPN/actions/runs/47077868699/job/144153738269) |

The total comprises 170 Python tests (including 135 bot tests), 3 TypeScript, 26 PostgreSQL 16.16 (including 9 Identity failure fixtures), 10 Backend Core, 51 Lifecycle, 3 web, 4 admin and 7 Boundary Core tests. Lint, type checking, builds, the inventory of 149 locked third-party releases and installed-wheel synthetic smoke also passed. The Visual workflow is separate from required Engineering. [Merged-main Engineering](https://github.com/Dimash313/ParallelVPN/actions/runs/47077868699/job/144153738726) · [Visual and CI audit](https://github.com/Dimash313/ParallelVPN/issues/79#issuecomment-7353426481)

## Integrated milestones

| PR | Verified main merge SHA | Integrated scope and audit |
|---|---|---|
| [PR #27](https://github.com/Dimash313/ParallelVPN/pull/27) | `27d6df4b1538f7a83bcb5f4fd5401ff65e78b94a` | P02 synthetic Mini App subscription, usage and device flows. G02 and G06 product acceptance remain open. [P02 assignment](https://github.com/Dimash313/ParallelVPN/issues/24) · [Builder synchronization](https://github.com/Dimash313/ParallelVPN/issues/28#issuecomment-7333111309) |
| [PR #49](https://github.com/Dimash313/ParallelVPN/pull/49) | `5fd0d001277eda81947e2a912e112c3a1b0f0a5f` | Offline public site and web cabinet. |
| [PR #55](https://github.com/Dimash313/ParallelVPN/pull/55) | `bd13b328ee13a040701976d56b19ac6da3bc8ae0` | Offline admin panel preview. |
| [PR #60](https://github.com/Dimash313/ParallelVPN/pull/60) | `e94007d04a936bd74c07d833ccd3218a501107d8` | Disposable Backend Core transaction fixtures. #66 added them to required Engineering. |
| [PR #66](https://github.com/Dimash313/ParallelVPN/pull/66) | `c71b0f431f98ef70d13a6983be0b0a71917145e0` | Required Backend Core transaction checks. [PR #60](https://github.com/Dimash313/ParallelVPN/pull/60) |
| [PR #67](https://github.com/Dimash313/ParallelVPN/pull/67) | `ce8607d63c37016798340b4478de6cce2fb6d86c` | Isolated lifecycle reference model. #73 added it to required Engineering. [Cross-contract review](https://github.com/Dimash313/ParallelVPN/issues/70#issuecomment-7350837783) |
| [PR #73](https://github.com/Dimash313/ParallelVPN/pull/73) | `b5df55586378e49a5970cd4cc6279383d2826c56` | Required lifecycle reference-model checks. [Boundary and CI audit](https://github.com/Dimash313/ParallelVPN/issues/79#issuecomment-7353426481) |
| [PR #77](https://github.com/Dimash313/ParallelVPN/pull/77) | `48f6df916b3317f55c29164fc2fdb0d321ae7573` | Disposable Boundary Core lock-key fixtures. #85 added them to required Engineering. [Scoped design and fixture PASS](https://github.com/Dimash313/ParallelVPN/issues/79#issuecomment-7353426481) · [Synchronization PASS](https://github.com/Dimash313/ParallelVPN/issues/80#issuecomment-7353971825) |
| [PR #78](https://github.com/Dimash313/ParallelVPN/pull/78) | `85fcf8b6556dd1dedfc59482541ac5161bb70124` | Required web and admin fixture tests and separate Visual coverage. [CI PASS](https://github.com/Dimash313/ParallelVPN/issues/79#issuecomment-7353426481) |
| [PR #85](https://github.com/Dimash313/ParallelVPN/pull/85) | `b4a8abf6a7db47cdd718c2709a1e00e7e2699d0d` | All seven Boundary Core fixtures run in required Engineering. [Mandatory CI PASS](https://github.com/Dimash313/ParallelVPN/issues/88#issuecomment-7356604442) |
| [PR #86](https://github.com/Dimash313/ParallelVPN/pull/86) | `446dd0fca51d43cdc667ef1da6654cd767078bb0` | Offline delivery recovery, uncertain-send handling and late RetryAfter correction. [Targeted offline PASS](https://github.com/Dimash313/ParallelVPN/issues/89#issuecomment-7357131859) |
| [PR #90](https://github.com/Dimash313/ParallelVPN/pull/90) | `1a9d54ed6ae0439338a611e2e9c8d0dcf27516f2` | Lifecycle model retains verified usage history and period isolation. The 16 additions bring the suite to 51. [Test-only PASS](https://github.com/Dimash313/ParallelVPN/issues/91#issuecomment-7370363590) |
| [PR #93](https://github.com/Dimash313/ParallelVPN/pull/93) | `2789cc97bb1459d02cedf6803c973c6b0b344dad` | Nine disposable PostgreSQL regressions cover actual constraint/row waits, cancellation/disposal and simulated loss of commit acknowledgment. [Preparation and test-only PASS](https://github.com/Dimash313/ParallelVPN/issues/95#issuecomment-7370849218) |
| [PR #94](https://github.com/Dimash313/ParallelVPN/pull/94) | `7b02f5da4c1e66973f5ea407e0043bd1d3da5494` | Bounded offline navigation session admission. [Offline scope PASS](https://github.com/Dimash313/ParallelVPN/issues/95#issuecomment-7370849218) · [Synchronization PASS](https://github.com/Dimash313/ParallelVPN/issues/96#issuecomment-7372193398) |
| [PR #98](https://github.com/Dimash313/ParallelVPN/pull/98) | `4de55507a6735ced16706141b937a7a1e67055b2` | Bounded offline acknowledgment and shared quote/membership tasks. Added 21 regressions. [Offline scope PASS](https://github.com/Dimash313/ParallelVPN/issues/99#issuecomment-7373898710) |

Audit #99 passed the final Identity **preparation** packet and the #98 **offline** bot changes within their respective scopes. The no-dev wheel smoke for the existing default API was author-reported. The auditor checked the lockfile closure and source, with local execution and artifact hashes still awaiting independent reproduction. The CI wheel smoke ran in the prepared engineering environment. Disposable Identity fault tests use generic fixture tables and simulate lost acknowledgments after local transaction resolution. Product SQL and transport-level ambiguous COMMIT remain future I1 evidence. [Final Identity packet](https://github.com/Dimash313/ParallelVPN/issues/35#issuecomment-7373482683) · [Audit #99](https://github.com/Dimash313/ParallelVPN/issues/99#issuecomment-7373898710)

## Contract baseline and release gates

| Contract | Exact blob on the checkpoint main |
|---|---|
| P-ID v0.4 | `5be4a5b9c6c37dec59c69a51dab97c328f503734` |
| P-LIFE v0.3 | `7182f51b0aa949e548c38441937512aa6f75717b` |
| P-PAY v0.2 | `6f74a4a7147e2701057087f22ea3055c49a0e8bf` |
| P-DATA v0.2 | `a425f500632a61d56769fdaf5caab9e0187004c2` |

The founder's contextual assent in #70 sets these versions as the baseline for isolated synthetic work. #75 records the candidate transaction boundary. Scoped technical reviews and repository merges establish their reviewed engineering scope. Authorized independent sign-off and explicit versioned, scoped acceptance still need separate records. The **105 product acceptance scenarios** across P-ID (26), P-LIFE (30), P-PAY (24) and P-DATA (25) remain unestablished. All 26 P-ID cases are unrun, with 11 prospective partial cases in I1. Same-account technical reviews carry no independent approval. [Baseline and technical disposition](https://github.com/Dimash313/ParallelVPN/issues/70#issuecomment-7350837783) · [Transaction candidate](https://github.com/Dimash313/ParallelVPN/issues/75#issuecomment-7352186516) · [Gate-preparation audit](https://github.com/Dimash313/ParallelVPN/issues/95#issuecomment-7370849218) · [Final preparation audit](https://github.com/Dimash313/ParallelVPN/issues/99#issuecomment-7373898710)

**Identity I1 remains blocked for runtime and schema.** The CTO checkpoint conditionally records the I1 engineering choices, Codex #1 as future owner of the shared UoW, registry and migration chain, the proposed `identity/` and `transactions/` paths, `0002_identity_i1`, a minimal probe pin and a dev-only adapter. I1-GATE-01 still requires authorized independent technical sign-off, founder acceptance of the exact synthetic P-ID v0.4 scope and the proposed target-bound step-up for every sign-out-everywhere call with zero surviving sessions or tokens, and explicit CTO release in #35. I1-GATE-02-TIME requires the reviewer to decide whether ID-04 permits the proposed earlier locked `t_stamp` for activity and audit, with a later sole final `t_auth` and no application DML after it. If strict equality is required, resolve the contract interpretation before release. GATE-03/04 evidence on actual product SQL, migration, failure handling and no-dev packaging is required on the future I1 candidate. [CTO decision checkpoint](https://github.com/Dimash313/ParallelVPN/issues/35#issuecomment-7373985345) · [Technical packet](https://github.com/Dimash313/ParallelVPN/issues/35#issuecomment-7373482683) · [Residual audit conditions](https://github.com/Dimash313/ParallelVPN/issues/99#issuecomment-7373898710)

**Other release gates remain open.** G02 visual acceptance, G04 backend acceptance, G05 provider, G06 Telegram/web acceptance, G07 commerce, G08 authorized staff surfaces, G09 operational/privacy/legal and G10 launch each require their own evidence and authorization. Current work uses synthetic data and offline fixtures. This checkpoint records no live deployment or commerce. Live identity, staff enrollment, provider provisioning, payments and customer data remain gated. [Roadmap](docs/ROADMAP.md)

## Implementation order

1. Record the narrow TIME interpretation, independent sign-off and founder decisions, then obtain explicit CTO scope release in #35. The CTO checkpoint closes the general preparation cycle. [Decision checkpoint](https://github.com/Dimash313/ParallelVPN/issues/35#issuecomment-7373985345)
2. After release, implement synthetic Identity I1 and allocate `0002_identity_i1` after `0001_synthetic_probe`. Preserve the disposable guard and pin probe tests to 0001 in the authorized scope. Review the exact I1 HEAD with migration/rollback, authority, deadline, cancellation and commit evidence, plus clean no-dev API smoke and the actual P-ID case results. [I1 paths and acceptance packet](https://github.com/Dimash313/ParallelVPN/issues/35#issuecomment-7373482683)
3. After reviewed I1 integration and separate CTO assignment, implement Subscription L1 against the shared Identity transaction boundary and allocate proposed `0003_subscription_l1`. The Lifecycle reference model already supplies synthetic evidence. Persistent lifecycle, quota and concurrency still require their own acceptance. [I1/L1 sequencing](https://github.com/Dimash313/ParallelVPN/issues/70#issuecomment-7350837783) · [Migration and transaction proposal](https://github.com/Dimash313/ParallelVPN/issues/75#issuecomment-7352186516)
4. Sequence provider capability and staged integration, Telegram/web flows, commerce and administration against the corresponding contracts, then operational readiness and explicit launch approval. Commerce, retention/deletion, legal/operator and production decisions remain assigned to their own gates. [Roadmap](docs/ROADMAP.md)
5. In parallel within its separate offline assignment, BOT2-03 continues with navigation handler admission in #101. Lifecycle/reclamation, durable and cross-process state, upstream dispatcher/transport queues and live Telegram evidence remain open. [BOT-007 assignment](https://github.com/Dimash313/ParallelVPN/issues/101) · [Offline bot limits and residual scope](https://github.com/Dimash313/ParallelVPN/issues/99#issuecomment-7373898710)

## Decision register
The founder approves product decisions and scope. Workstream owners remain proposed until assigned. Detailed scope acceptance requires a separately recorded decision.

| ID | Decision / status | Owner | Evidence or blocking gate |
|---|---|---|---|
| D01 | Confirmed: ParallelVPN, Telegram-first direction, website/cabinet/connect page | Founder | Prior project conversation; G01 scope record |
| D02 | Confirmed: two diagonal bars concept, monochrome, dark bot art, Light/Dark/Auto, motion, RU/EN/AR | Founder | Prior brand/design conversation; G02 assets/visuals |
| D03 | Proposed: P01–P07 detailed launch scope and workstream split | CTO | Detailed launch scope still awaits founder approval |
| D04 | G03 implementation selects Python 3.12, FastAPI/aiogram and Node 24/TypeScript for synthetic scaffolding; broader architecture remains proposed | CTO | Issue #3 authorization; pinned versions and provenance in ENGINEERING.md and lockfiles; exact-head technical review and merge recorded above |
| D05 | P-ID v0.4 synthetic baseline recorded. I1 authorization and TIME remain open. | Founder + CTO + Backend | [#35 decision checkpoint](https://github.com/Dimash313/ParallelVPN/issues/35#issuecomment-7373985345) |
| D06 | P-LIFE v0.3 synthetic baseline and reference model integrated. Persistent lifecycle and trial/device/traffic policy gates remain open. | CTO + Backend | L1 scope after I1, provider capability at G05 |
| D07 | P-PAY v0.2 synthetic baseline recorded. Founder target is **99 RUB for 30 days and 1 device**, with commercial tariff approval pending. | Founder + CTO + Backend | Pricing, quote rules, promo/referral, refunds and renewal terms remain open. [#100](https://github.com/Dimash313/ParallelVPN/issues/100) |
| D08 | P-DATA v0.2 synthetic baseline recorded. Privacy/legal, retention, consent and deletion release remain open. | CTO + Backend | Separate approval before real data collection, G04/G09 |
| D09 | Open: asset provenance/license, UI tokens, motion budget, localization matrix P-UX | Design + Frontend | G02 |
| D10 | Open: provider/license, deployment topology, hosting/domains/costs | CTO + Backend | G05/G09, separate approval before provisioning |
| D11 | Open: jurisdiction, operator eligibility, provider/Telegram payment rules | Founder + CTO | G07/G09 before actual funds or production |
| D12 | Dependency license/provenance inventory recorded for G03; project license still open | CTO + Founder | DEPENDENCIES.json and hash-verified legacy wheel license evidence; no package publication or open-source license grant; founder selects project license |
| D13 | Open: monitoring, incident/restore/rollback owners | CTO + Backend | G09 |
| D14 | Confirmed direction for one configurable subscription with initial 30/90/180/360-day options and 1–10 device slots | Founder | [Issue #28](https://github.com/Dimash313/ParallelVPN/issues/28). Prices, currency, allowances, discounts and lifecycle rules await contract acceptance |

## Earlier integration evidence

- G01 [final technical PASS](https://github.com/Dimash313/ParallelVPN/issues/2#issuecomment-7311540618) covered candidate `dcbff0a304da68a363946c2c83f46db0793aedf2`. Earlier candidates retain their historical CHANGES REQUIRED verdicts. [PR #1](https://github.com/Dimash313/ParallelVPN/pull/1) was squash-merged at `80bd5d95165a119f6cbd4f19de89de3a247f676e` on 2026-12-01 at 12:53 UTC.
- G03 [technical PASS](https://github.com/Dimash313/ParallelVPN/issues/7#issuecomment-7314239308) covered `12c2a8384c0a55735abf0a5bb163de0b295b66d8`. [Exact-head CI](https://github.com/Dimash313/ParallelVPN/actions/runs/46663497331) passed **Engineering checks** and **Secret scan**. [PR #5](https://github.com/Dimash313/ParallelVPN/pull/5) was squash-merged at `8296ba4e1cadb610d8605dbdaa5a4b53855b885e` on 2026-12-01 at 17:28 UTC. The synthetic Python API/bot/worker, TypeScript loopback tools, locks, provenance inventory and workflow are documented in [ENGINEERING.md](ENGINEERING.md).
- The visual branch at that checkpoint incorporated [PR #9](https://github.com/Dimash313/ParallelVPN/pull/9) from main commit `5344ba446bad2428c480a1059aad2f1e8947ef0e`. The draft Core contracts and synthetic PostgreSQL checks are inherited from main. Approval of the contracts remains a separate gate.
- Main commit `6d5016b642586aa4d2392939b51bab2141881a7f` includes [PR #12](https://github.com/Dimash313/ParallelVPN/pull/12), the offline edit-first bot delivery work. This integration evidence is separate from G02.
- The pre-merge [BOT2-01 candidate](https://github.com/Dimash313/ParallelVPN/issues/84) added bounded delivery and reconciliation in the offline bot harness. Its [rate-limit follow-up](https://github.com/Dimash313/ParallelVPN/issues/88#issuecomment-7356604442) covered matching late `RetryAfter` responses, the monotonic cooldown boundary and invalid rejection evidence in the fixture tests. Live transport and durable session reconciliation remain outside this scope.
- The historical synchronization used main `2fe817af23308e59d723c9df275f2b57c4cd866e`, the merge of [PR #16](https://github.com/Dimash313/ParallelVPN/pull/16). Its draft P-PAY contract and synthetic billing adapter registry are inherited from main.
- The integration base `35dc3a931f92c3f2be0e420930c9cc9c63f76043` includes [PR #19](https://github.com/Dimash313/ParallelVPN/pull/19). The P-ID v0.2 candidate, disposable PostgreSQL safeguards and related tests match main.
- [PR #6](https://github.com/Dimash313/ParallelVPN/pull/6) was squash-merged at `e73e176c394ab73e4f2f52734f992cec5a435666` after the [targeted integration PASS](https://github.com/Dimash313/ParallelVPN/issues/22#issuecomment-7323645384) at `7df6ccc031bb12a3f5a1d4e7537f59e22d430694`. The merge establishes scoped integration. Full G02 acceptance remains open.
- [PR #25](https://github.com/Dimash313/ParallelVPN/pull/25) merged at `488fed9bff1ff85ef44bad0149f112475f8336d2`, adding the P-ID v0.3 candidate and acceptance matrix.
- [PR #31](https://github.com/Dimash313/ParallelVPN/pull/31) merged at `c4279a3b79d584bf4030ec3a25d7d0ce1637bb28` on 2026-12-02 at 02:44 UTC. PR #27 inherited the P-ID v0.4 candidate, test plan and identity fixture tests from that main revision. Its synchronized Mini App preview and shared visual packages matched the button revision at `30a1b7ebe7feebe77228debe5a96d5c430da765a`. [Synchronization assignment](https://github.com/Dimash313/ParallelVPN/issues/28#issuecomment-7333111309)
- [Ruleset #28473082](https://github.com/Dimash313/ParallelVPN/rules/28473082) was rechecked via GitHub API for cycle 033. Active on the default branch. No bypass actors, deletion and force-push restrictions, linear history, squash-only PRs, and conversation resolution. GitHub Actions contexts **Engineering checks** and **Secret scan** are required. Strict up-to-date enforcement is false, and the required approving review count is zero. Exact-head re-review and founder authorization remain process gates.
- The G01 and G03 technical verdicts record their same-account review limitation. GitHub merge events establish integration. Independent reviewer identity and separately recorded acceptance remain governance evidence to confirm.

## G02 · PARALLEL-VISUAL-001 and PARALLEL-VISUAL-002

[PR #6](https://github.com/Dimash313/ParallelVPN/pull/6) added the isolated
Mini App prototype and visual packages. Its original candidate
`3240d34d746c1496e7a79b735bbe55eaffd3a149` received
[VIS-01–05](https://github.com/Dimash313/ParallelVPN/issues/7#issuecomment-7314239308).
The [CTO assignment](https://github.com/Dimash313/ParallelVPN/issues/4#issuecomment-7319382429)
authorized synchronization with the engineering main and updates within the
existing draft. The requester confirmed logo publication in this repository.
See [branding](packages/branding/README.md) for source and asset checksums and
[prototype evidence](design/preview/evidence/README.md) for browser checks and
review materials.

The [Issue #15 technical audit](https://github.com/Dimash313/ParallelVPN/issues/15#issuecomment-7320734844)
recorded PASS for the synthetic prototype at `b0b38c2fb4bb31cb188f38ab1d09985c12ae3da4`.
That verdict applies to the reviewed revision. Under the next
[CTO assignment](https://github.com/Dimash313/ParallelVPN/issues/4#issuecomment-7321773402),
the existing PR added a personal demo invitation link, separate promo entry,
and a bounded fallback renderer. Exact-HEAD CI and repeat review apply to
the revised candidate. Source ZIP integrity and all six tracked logo files
were checked again against the original task attachment. The recorded
publication permission and independent access limitations are in [branding](packages/branding/README.md).

The [Issue #21 audit](https://github.com/Dimash313/ParallelVPN/issues/21#issuecomment-7322795320)
recorded a scoped technical PASS at `6755076f5154af1e43c5c6ff3798fb60b6a55c05`.
Under the [integration assignment](https://github.com/Dimash313/ParallelVPN/issues/4#issuecomment-7322932843),
the merge preserved the preview, visual packages and Visual workflow byte-for-byte
at that revision. The synchronized head received a targeted integration PASS. [Issue #22](https://github.com/Dimash313/ParallelVPN/issues/22#issuecomment-7323645384)

Representative Android Chrome and Telegram WebView measurements, approval of
performance budgets, complete manual accessibility validation, independent
exact-head review and founder visual approval remain open for G02.

## Founder decision addendum — 2026-12-03, cycle 039
D15 / P08 **ParallelVPN Acquisition**: mandatory commercial-launch scope approved by founder, [Founder decision #117](https://github.com/Dimash313/ParallelVPN/issues/117). Detailed P-ACQ policies, versioned acceptance, assigned implementation and independent review pending. G06/G07/G08/G09/G10 dependency track recorded in ROADMAP.md. This addendum does not update the historical cycle 033 CI checkpoint or authorize implementation, runtime/schema, ad spending, actual data collection or payouts. PR #114 is merged at `53f4b663067bbf7130a3554835eb66d386aab653`; the Acquisition documentation awaits scoped review. I1-GATE-01/TIME and all existing release gates unchanged.
