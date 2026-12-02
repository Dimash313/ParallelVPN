# PARALLEL-ADMIN-001 · Offline administrative preview

The single-page preview uses the existing ParallelVPN wordmarks, icons, UI
tokens, rail layout, Mesh animation and Mini App display fixtures. All files
for this increment live in `apps/admin-preview`. The server uses Node's
standard library and serves an allowlist on loopback.

## Run

Use the repository-pinned Node version.

```sh
node apps/admin-preview/serve.mjs
```

Open `http://127.0.0.1:3000/`. Use the demo role selector to inspect four
separate views. It selects synthetic screens and conveys no staff authority.

| Demo role | Scope |
| --- | --- |
| Administrator | Redacted account, subscription, traffic, devices, draft catalog settings, campaigns and local audit |
| Support | Assigned redacted synthetic cases |
| Billing policy | Read-only fixture provider policy and payment history |
| Auditor | Read-only synthetic audit log |

All roles have an overview and local health view. Accounts can display a
current, unknown or stale fixture snapshot. Stale values carry their sample
date. The catalog uses the shared 30/90/180/360-day and 1–10 device options.
Price and traffic allowance remain status markers in each configuration.

The campaign editor defaults to a global percentage. Optional scopes cover
term, device count, eligible category or promo code. The form validates
the date range and edits a simulated draft, scheduled or paused state.
Notification title, message, channel, audience and discount update in the
local preview. For both audience choices, the editor explains that future
marketing notifications will exclude recipients who opted out and depend on
approval of the consent and eligibility policy. The notice describes future
behavior. The preview uses fixture audiences and has no recipient selection
or dispatch. A simulated schedule does not trigger any work.

Campaigns, catalog flags and synthetic audit events live only in memory.
Reload or use **Reset demo session** to restore fixtures. Browser storage
retains language and theme preferences only. The role separation illustrates
ID-03 and PAY-05 boundaries. Live staff authorization, payment execution,
notification dispatch, external services, user data and deployment are
outside the prototype.

## Verify

```sh
node --test --test-isolation=none apps/admin-preview/check.mjs
npm --prefix design/preview ci --ignore-scripts
npm --prefix design/preview exec -- playwright install --only-shell chromium
EVIDENCE_DIR=/tmp/parallel-admin-001 node apps/admin-preview/browser-check.mjs
```

The isolated Chromium checks exercise navigation, role scoping, account
snapshots, campaign creation and validation, catalog draft isolation,
notification text rendering, reset, Auto and reduced motion. The audience
control exposes the localized policy notice for both choices in RU/EN/AR.
The browser checks cover
RU/EN/AR in Dark and Light, three widths, and simulated 200% text at
320 px. The screenshots use reduced motion for reproducibility.

- [Overview · desktop · RU / Dark](evidence/overview-ru-dark.png)
- [Campaign and notification · desktop · EN / Dark](evidence/campaign-en-dark.png)
- [Redacted account · mobile · AR / RTL / Light](evidence/accounts-ar-light.png)

The required Engineering checks run the admin fixture tests at the PR head.
Secret scan remains a separate required check. The non-required Visual checks
run the Chromium suite for relevant pull requests, including changes to this
preview, and for pushes that change `visual.yml`. Screenshots are uploaded to
the `admin/` directory of the `visual-<head>` artifact. Physical devices and
manual assistive-technology checks remain outside browser evidence.
