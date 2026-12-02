# Mini App evidence

PARALLEL-SUBSCRIPTION-001 updates the P02 Mini App on main
`488fed9bff1ff85ef44bad0149f112475f8336d2`.
[Mini App scope](https://github.com/Dimash313/ParallelVPN/issues/24) ·
[Device buttons revision](https://github.com/Dimash313/ParallelVPN/issues/28#issuecomment-7332886601) ·
[Draft PR and CI](https://github.com/Dimash313/ParallelVPN/pull/27)

## Screens from Chromium

| Screen | Capture |
| --- | --- |
| Russian overview | [Dark](dark-overview-ru.png) |
| Subscription details | [Dark, EN](dark-subscription-en.png) |
| Unknown data | [Dark, EN](dark-unknown-en.png) |
| Subscription builder with unconfigured terms | [Desktop, Dark, EN](dark-subscription-builder-en.png) · [Mobile viewport, Light, AR and RTL](light-subscription-builder-ar.png) |
| Labeled developer quote | [Dark, EN](dark-subscription-quote-sample-en.png) |
| Payment history | [Light, AR and RTL](light-payments-ar.png) |
| Registered devices | [Dark, AR and RTL](rtl-devices-ar.png) |

## Verification

From the repository root with the pinned browser dependencies installed:

```sh
npm --prefix design/preview run check
CAPTURE=1 EVIDENCE_DIR=/tmp/parallel-miniapp-evidence npm --prefix design/preview test
```

The fixture checks cover all 40 selections, unconfigured and labeled sample
values, cancellation, and stale, mismatched and out-of-order quotes. The
browser suite checks the developer opt-in, both selection groups, grid and
localized button order, keyboard and focus, immediate removal of the previous
quote, retry, navigation, zero and unknown values, payment history, device and
promo changes, referrals and preferences. It covers themes, RTL, 320 px,
simulated 200% root text and reduced motion.

The standard preview shows unconfigured cost and traffic allowance. The
developer sample uses local fixtures. Physical Telegram WebView and manual
accessibility review, Backend contracts and full G02 acceptance are pending.
