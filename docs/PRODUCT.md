# Master Product Specification

## Purpose and boundaries
ParallelVPN is a Telegram-first commercial VPN subscription product for lawful privacy and connectivity. Use maintained network components through an adapter rather than implement cryptography or a native VPN client in the first release. Competitor recordings inform user-visible workflows only; no copying assets, code or unverified claims about competitors' internals.

The founder recorded the [Parallel Core product direction](PARALLEL-CORE.md#product-scope) in D16. It covers universal performance improvements, profile priorities and conditional Shield scope. Existing launch scope and approval requirements continue to apply.

## Product surfaces (proposed launch requirements)
P01–P07 are proposed requirements, not implemented or independently approved capabilities. P08 Acquisition is a founder-approved mandatory launch requirement; detailed policy and implementation acceptance remain open. Their acceptance and open decisions are tracked in STATE.md.

| ID | Surface | Required capabilities |
|---|---|---|
| P01 | Telegram bot | Onboarding, account status, trial eligibility, plan and renewal navigation, connect page, support, language, payment confirmations, notification preferences, referrals. Edit the navigation message where feasible; fallback to a new message when editing fails. |
| P02 | Mini App | Home, subscriptions, devices, traffic, plans, billing history, referrals/promos, profile, help, theme and motion preferences. |
| P03 | Official site | Product explanation, compatible platforms, transparent plans, support, privacy policy and terms; clear service limitations. |
| P04 | Web cabinet | Secure account login and the same subscription, device, traffic and billing state as Mini App; no duplicate accounts or balances. |
| P05 | Connect page | Platform selection, compatibility information, official client references, access status and protected subscription management. Client-dependent behavior must be verified. |
| P06 | Admin | Role-limited users, subscriptions, device limits, traffic, plans, payment reconciliation, support, health, promotions, notifications and audit records. |
| P07 | Core | Identity, entitlements, lifecycle, provider adapter, transactional commerce, localization, notifications, observability. |
| P08 | Acquisition | Advertising campaign links, source/contractor, target/unit cost/budget and lifecycle; unique verified new-user attribution separate from referrals; assigned partner aggregate progress; owner cohort and financial analytics. |

## Acquisition — mandatory launch requirement
[Founder decision #117](https://github.com/Dimash313/ParallelVPN/issues/117), 2026-12-03. ACQ-01–05 require multi-campaign management, pause/resume/complete/archive, nonduplicated confirmed acquisition and fraud review, limited partner access, source-level conversion/revenue and CPA/CAC/LTV/ROAS/ROI with actual and forecast separated. Partner views expose only assigned campaign target, confirmed count, remaining count, progress and status; no customer data, unrelated campaigns, payments or internal financials. Preserve lawful historical statistics; archive is not a retention exception. No automatic referral reward for advertising transitions. Small batches across sources are the initial business direction, not spending authorization. Proposed P-ACQ contract must resolve qualification, attribution precedence/window, budget and late-event boundaries, partner grants, correction, financial definitions and privacy before affected implementation. No automatic contractor payout or real tracking collection is authorized by this decision.

## Account and lifecycle
- One internal account mapped to verified Telegram identity; no trust in unsigned client claims. Web session design must be reviewed.
- Trial: one eligibility decision per account under a transparent abuse policy. Trial duration, quota and device limit remain TBD.
- Subscription states: pending, active, expired, exhausted, suspended, revoked; refunds and reconciliation tracked independently. Define state precedence and transitions before implementation.
- Show server-authoritative expiry, total quota, used and remaining quota, and freshness of measurements; no fabricated real-time data.
- Device registration/revocation and limits depend on verified client capabilities. Show registered devices, not unsupported claims of live device presence. Notify on confirmed new registrations; do not equate import with actual connection.
- Plans: proposed monthly/quarterly/semiannual/annual periods; quantities, exact prices and traffic limits TBD. Show terms and renewal consent; no automatic charge without authorization.
- Purchase and renewal: verified payment event -> durable transaction -> entitlement update -> notification. Never grant from an unverified client redirect.
- Promos and referrals: transparent eligibility, limits and anti-abuse rules; no self-referral or fabricated reward. Reward amounts and partner program terms TBD.
- Support: FAQ, issue reporting, contact, and account deletion/privacy request process.

## Localization and visual requirements
Russian, English, Arabic; RTL layout for Arabic. Dark / Light / Auto. Dark monochrome bot artwork, two diagonal parallel bars, no music or imagery of living beings; no copied competitor visuals.

## Launch scope
Subject to founder acceptance of the proposed scope, core surfaces P01–P07 and founder-approved mandatory P08 Acquisition, usable subscription lifecycle, tested device/traffic accounting, secure support and approved payment route are required for commercial release. Partner payouts, additional packages and auto-renewal are conditional on commercial/legal validation; native clients and app stores are post-launch research. Do not market unvalidated features.

## Acceptance
End-to-end test with simulated accounts covers onboarding, trial, purchase, renewal, expiry, quota, device removal, duplicate payment event, provider outage, notifications, refund and deletion. Acquisition additionally requires synthetic end-to-end campaign, attribution, partner isolation, replay/budget/metric and deletion scenarios under ACQ-01–05. Mobile/desktop and RTL layouts must be tested. Live provider and real commerce require separate approved staging verification. All unresolved claims and policy decisions are tracked in STATE.md.

## Mandatory policy contracts and acceptance (proposed requirements)
- P-ID (CTO + Backend, before G04 affected implementation): approve identity/session contract and user/support/admin permission matrix covering verified account linking, recovery, sensitive changes with reauthentication, session invalidation and resource-level authorization. Negative cases: cross-account access, stale/replayed authentication, revoked session, linking collision, unauthorized recovery/change and privileged actions. Unverified identity must not grant access.
- P-LIFE (CTO + Backend, before G04 affected implementation): approve state precedence and transitions for overlapping expiry, exhaustion, suspension and revocation; quota units/rounding, renewal/reset policy, stale/unknown usage and concurrent transitions. Test zero/exact/exceeded quota, expiry boundary, simultaneous renewal/revocation, provider outage/reconciliation and truthful pending/degraded/error states. Unsupported device facts remain unknown; verify supported facts at G05.
- P-PAY (CTO + Backend, before G07 affected implementation): approve commerce policy with account/amount/currency/plan matching, verified events, idempotent ledger, out-of-order delivery, duplicate refunds, reversals and reconciliation failures. Test every listed negative case and customer-visible pending/failed/refunded/disputed outcomes with synthetic funds. Real commerce requires documented lawful operator eligibility, applicable jurisdiction, payment rules and approved customer/refund terms.
- P-DATA (CTO + Backend, before real collection): approve field inventory, processor responsibilities, retention, deletion, exceptions and redaction tests per SECURITY.md. G04 synthetic data only until this gate is met.
- P-UX (Design + Frontend, G02): approve and verify DESIGN.md/MOTION.md accessibility, localization, theme, asset and performance criteria. Final policies remain open behind their gates; this list defines their required coverage, not completed implementation.
- P-ACQ (CTO + Backend, candidate contract to be assigned after cycle 039): approved acquisition, advertising/referral separation, accounting/analytics and partner permission policies before affected work; align with P-ID/P-LIFE/P-PAY/P-DATA. See #117 and ROADMAP.md. No implementation approval implied.
