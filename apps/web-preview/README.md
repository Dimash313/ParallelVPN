# PARALLEL-WEB-001

The public site (`/`) and demo cabinet (`/cabinet/`) run as two routes of
one isolated buildless preview. They share navigation, appearance
preferences and a local server. The preview imports the existing approved
wordmarks, theme tokens, icons, transitions and geometry from `packages/`.
It reuses the Mini App's fixture adapter, subscription options, formatters,
quote and record renderers. The two routes never write subscription data.

## Run locally

Use the repository-pinned Node version.

```sh
npm --prefix apps/web-preview run dev
```

Open `http://127.0.0.1:3000/` for the site or
`http://127.0.0.1:3000/cabinet/` for the cabinet. The server binds to
loopback by default and serves only the required preview files. There is
no deployment configuration and the browser uses local assets only.

The website describes lawful VPN use, shows the pending compatibility
list and offers all 40 subscription configurations. Cost and traffic
allowance are unconfigured. Support answers and draft terms and privacy
sections are included. The cabinet shows a sample identity, subscription
status and expiry, traffic, devices and payment history. Profile settings
retain language, theme and motion in browser storage. The **Data example**
selector shows standard, zero, unknown and stale fixture states. Switching
examples does not edit the account or create a transaction.

The prototype uses no real sign-in, Telegram connection, payments, support
submission, client downloads, VPN connections or publishing. Compatibility
and legal terms await verification and approval.

## Verify

```sh
npm --prefix apps/web-preview run check
npm --prefix design/preview ci --ignore-scripts
npm --prefix design/preview exec -- playwright install --only-shell chromium
EVIDENCE_DIR=/tmp/parallel-web-001 npm --prefix apps/web-preview test
```

The browser suite uses the Mini App's pinned Chromium and axe tooling.
It checks local routing and resources, keyboard/FAQ navigation, the
subscription builder, settings and persistence, Auto and reduced motion,
both routes in RU/EN/AR at 1440, 390 and 320 px in Dark and Light, and
zero/unknown/stale cabinet data. Chromium screenshots use reduced motion
for reproducible frames.

- [Public site · RU / Dark](evidence/site-ru-dark.png)
- [Subscription builder · EN / Dark](evidence/builder-en-dark.png)
- [Cabinet · EN / Dark](evidence/cabinet-en-dark.png)
- [Mobile cabinet · AR / RTL / Light](evidence/cabinet-ar-light.png)

The repository's Engineering checks and Secret scan run at the PR head.
The isolated web browser suite is a separate local check. The existing
Visual workflow targets the Mini App paths. Physical devices and manual
assistive-technology checks remain outside browser evidence.
