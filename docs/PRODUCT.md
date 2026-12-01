# Master Product Specification

## Purpose and boundaries
ParallelVPN is a Telegram-first commercial VPN subscription product for lawful privacy and connectivity. Use maintained network components through an adapter rather than implement cryptography or a native VPN client in the first release. Competitor recordings inform user-visible workflows only; no copying assets, code or unverified claims about competitors' internals.

## Product surfaces (proposed launch requirements)
P01–P07 are proposed requirements, not implemented or independently approved capabilities. Their acceptance and open decisions are tracked in STATE.md.
| ID | Surface | Required capabilities |
|---|---|---|
| P01 | Telegram bot | Onboarding, account status, trial eligibility, plan and renewal navigation, connect page, support, language, payment confirmations, notification preferences, referrals. Edit the navigation message where feasible; fallback to a new message when editing fails. |
| P02 | Mini App | Home, subscriptions, devices, traffic, plans, billing history, referrals/promos, profile, help, theme and motion preferences. |
| P03 | Official site | Product explanation, compatible platforms, transparent plans, support, privacy policy and terms; clear service limitations. |
| P04 | Web cabinet | Secure account login and the same subscription, device, traffic and billing state as Mini App; no duplicate accounts or balances. |
| P05 | Connect page | Platform selection, compatibility information, official client references, access status and protected subscription management. Client-dependent behavior must be verified. |
| P06 | Admin | Role-limited users, subscriptions, device limits, traffic, plans, payment reconciliation, support, health, promotions, notifications and audit records. |
| P07 | Core | Identity, entitlements, lifecycle, provider adapter, transactional commerce, localization, notifications, observability. |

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
Subject to founder acceptance of the proposed scope, core surfaces P01–P07, usable subscription lifecycle, tested device/traffic accounting, secure support and approved payment route are required for commercial release. Partner payouts, additional packages and auto-renewal are conditional on commercial/legal validation; native clients and app stores are post-launch research. Do not market unvalidated features.

## Acceptance
End-to-end test with simulated accounts covers onboarding, trial, purchase, renewal, expiry, quota, device removal, duplicate payment event, provider outage, notifications, refund and deletion. Mobile/desktop and RTL layouts must be tested. Live provider and real commerce require separate approved staging verification. All unresolved claims and policy decisions are tracked in STATE.md.
