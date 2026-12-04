# ParallelVPN web preview

The public site (`/`), demo cabinet (`/cabinet/`) and offline connection page
(`/connect/`) run as routes of one isolated buildless preview. They share
navigation, appearance preferences and a local server. The preview imports the existing approved
wordmarks, theme tokens, icons, transitions and geometry from `packages/`.
It reuses the Mini App's fixture adapter, subscription options, formatters,
quote and record renderers for the site and cabinet.

## Run locally

Use the repository-pinned Node version.

```sh
node apps/web-preview/serve.mjs
```

Open `http://127.0.0.1:3000/` for the site,
`http://127.0.0.1:3000/cabinet/` for the cabinet, or
`http://127.0.0.1:3000/connect/` for the connection page. The server binds
to loopback by default and serves only the required preview files.
`/cabinet` and `/connect` redirect to their trailing-slash routes for
GET and HEAD. The browser uses local assets only.

The website describes lawful VPN use, shows the pending compatibility
list and offers all 40 subscription configurations. Cost and traffic
allowance are unconfigured. Support answers and draft terms and privacy
sections are included. The cabinet shows a sample identity, subscription
status and expiry, traffic, devices and payment history. Profile settings
retain language, theme and motion in browser storage. The **Data example**
selector shows standard, zero, unknown and stale fixture states. Switching
examples does not edit the account or create a transaction.

The site and cabinet share six support topics for plans, access, sample
data, traffic and devices, refunds, and privacy and deletion requests.
The topics open and close in place. The support, refund and privacy request
channel is unconfigured. The connection page links to support on the site.

**Cabinet → Settings → Notifications** uses the Mini App's demo preference
model and localized labels. Necessary service and security notices are
explained separately. Optional marketing begins off with no choice recorded.
The demo choice persists during in-page navigation and display or fixture
changes. It resets on reload or when opening a new document. Offers and
subscription management stay available with either choice. The prototype
keeps the choice in page memory and records no consent or dispatch.

The connection page lets you select a platform without signing in.
Compatibility is pending verification for every platform, and access
status is unknown. The platform choice lives on the page. Language,
theme and motion use the existing web preferences.

The prototype uses no real sign-in, Telegram connection, payments, support
submission, client downloads, VPN connections or publishing. Compatibility
and legal terms await verification and approval.

## Verify

```sh
node --test --test-isolation=none apps/web-preview/check.mjs
npm --prefix design/preview ci --ignore-scripts
npm --prefix design/preview exec -- playwright install --only-shell chromium
EVIDENCE_DIR=/tmp/parallel-web-visual node apps/web-preview/browser-check.mjs
```

The browser suite uses the Mini App's pinned Chromium and axe tooling.
It checks local routing and resources, keyboard/FAQ navigation, the
subscription builder, settings and persistence, Auto and reduced motion,
all three routes in RU/EN/AR at 1440, 390 and 320 px in Dark and Light,
the connection page and cabinet in Auto, and zero/unknown/stale cabinet data.
Notification checks cover native keyboard selection and focus, both choices,
200% text at 320 px, retention and reload reset, and unchanged records,
storage and requests on selection. The connection page checks also cover
platform selection, keyboard navigation, localized status and the absence
of external requests. The expanded support matrix on the site and cabinet
covers RU/EN/AR, Dark/Light/Auto, Tab, Enter and Space, visible focus, and
200% text at 320 px. It checks that toggling topics leaves the URL, storage,
requests, records, builder and notification choices unchanged. Chromium
screenshots use reduced motion for reproducible frames.

- [Public site · RU / Dark](evidence/site-ru-dark.png)
- [Subscription builder · EN / Dark](evidence/builder-en-dark.png)
- [Cabinet · EN / Dark](evidence/cabinet-en-dark.png)
- [Mobile cabinet · AR / RTL / Light](evidence/cabinet-ar-light.png)

The required Engineering checks run the web fixture tests at
the PR head. Secret scan remains a separate required check. The non-required
Visual checks run the Chromium suite for relevant pull requests, including
changes to this preview, and for pushes that change `visual.yml`. Screenshots
are uploaded to the `web/` directory of the `visual-<head>` artifact. Physical
devices and manual assistive-technology checks remain outside browser evidence.
