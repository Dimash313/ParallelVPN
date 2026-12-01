# PARALLEL-MINIAPP-001 evidence

[Issue #24](https://github.com/Dimash313/ParallelVPN/issues/24) advances the
P02 Mini App preview from main `e73e176c394ab73e4f2f52734f992cec5a435666`.
The PR lists the submitted HEAD and exact-HEAD CI.

## Screens from Chromium

| Screen | Capture |
| --- | --- |
| Russian overview | [Dark](dark-overview-ru.png) |
| Subscription details | [Dark, EN](dark-subscription-en.png) |
| Unknown data | [Dark, EN](dark-unknown-en.png) |
| Plan examples | [Dark, EN](dark-plans-en.png) |
| Payment history | [Light, AR and RTL](light-payments-ar.png) |
| Registered devices | [Dark, AR and RTL](rtl-devices-ar.png) |

## Verification

From the repository root with the pinned browser dependencies installed:

```sh
npm --prefix design/preview run check
CAPTURE=1 EVIDENCE_DIR=/tmp/parallel-miniapp-evidence npm --prefix design/preview test
```

The fixture checks verify supplied statuses, cancellation and out-of-order
responses. The browser suite checks navigation and focus, zero and unknown
values, stale and unavailable data, error and retry, empty and ready
views, plan and payment fixtures, local device and promo changes, and
unchanged referral and preference flows. It covers themes, RTL, 320 px,
simulated 200% root text and reduced motion. The prototype makes no data
requests.

Physical Telegram WebView and accessibility sign-off remain open. The
preview uses fictional credits and local fixtures. Backend contracts and
full G02 acceptance remain pending.
