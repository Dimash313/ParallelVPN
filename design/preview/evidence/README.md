# PARALLEL-VISUAL-001 verification

Scope: G02 visual prototype for [Issue #4](https://github.com/Dimash313/ParallelVPN/issues/4).
Base: `80bd5d95165a119f6cbd4f19de89de3a247f676e`.
The draft PR description identifies the submitted HEAD. Visual approval and
independent review are pending.

## Screenshots

Captured from the running prototype in Chromium.

| Screen | Theme and viewport | Screenshot |
| --- | --- | --- |
| Russian Overview | Dark, 1440 × 900 | [PNG](dark-overview-ru.png) |
| English Overview | Light, 390 × 972 | [PNG](light-overview-en.png) |
| Arabic Devices with visible navigation focus | Dark, RTL, 390 × 844 | [PNG](rtl-devices-ar.png) |
| Arabic Overview after reloading with ambient motion disabled | Light, RTL, 390 × 972 | [PNG](rtl-motion-off-ar.png) |

## Reproduce

```sh
npm --prefix design/preview run check
npm --prefix design/preview run dev
```

In another terminal with Playwright 1.62.1 and Chromium available, run:

```sh
node design/preview/browser-check.mjs
```

Set `PLAYWRIGHT_MODULE` if Playwright is installed outside the working
directory, `CHROMIUM_PATH` for a system Chromium, `AXE_SOURCE` to the
axe-core 4.11.1 browser script for the optional accessibility scan, and
`CAPTURE=1` to regenerate the screenshots.

## Verified

- The Node checks cover locale parity and the English fallback, registration
  limits, removal, promo idempotency, brand SHA-256 and JavaScript syntax.
- Browser checks cover the selected tab and panel, Back, the skip link,
  directional keyboard navigation, accessible names, modal focus and Escape,
  device limit and empty states, promo success and errors, clipboard, FAQ,
  persisted language/theme/motion, Auto with emulated system and mocked
  Telegram settings, reduced motion and simulated visibility and battery events.
- Four layout settings cover the five screens in each language and each
  explicit theme. The settings are 1440 × 900, 390 × 844, 320 × 740, and
  320 × 740 with 200% root text size. Each combination checks navigation,
  active-panel semantics and horizontal overflow. All 120 combinations passed.
- axe-core 4.11.1 reported zero automated violations across 30 scans at
  390 × 844. Its color-contrast rule flagged some elements for manual review.
- Contrast checks use computed palette colors for text, inputs, focus
  and progress indicators. The sampled text pairs were at least 6.10:1 in
  both themes. The sampled non-text pairs were at least 3.83:1 in Dark
  and 3.57:1 in Light.

## Performance

[Chromium results](chromium.json) record the emulated samples. Both use a
360 × 800 mobile viewport, 4× CPU throttling via CDP and five seconds
of ambient animation on Overview. Frame timing comes from
`requestAnimationFrame`. CPU task duration and JS heap come from CDP
during the separate idle sample without the frame monitor.
Encoded network bytes include response overhead. Decoded bytes count the
app and its loaded assets. The run observed 71.2 KiB decoded,
16.8 ms p95 frame interval, 1.4% of intervals above 32 ms, zero long tasks,
128 ms of idle main-thread work, and 2.07 MiB of used JS heap.

Proposed G02 budgets for a 60 Hz low-end Android reference device, subject to
approval:

| Metric | Proposed target |
| --- | --- |
| Decoded initial route | ≤ 120 KiB |
| 95th-percentile frame interval | ≤ 24 ms |
| Intervals above 32 ms | ≤ 2% |
| Long tasks while Overview is idle | 0 per 5 sec |
| Main-thread task duration while Overview is idle | ≤ 250 ms per 5 sec |
| Used JS heap after the 5-second sample | ≤ 12 MiB |
| Hidden tab or low battery when supported | Ambient compositor animation paused |
| Reduced motion or user override | Static artwork and no decorative transitions |

For device acceptance, run the same scenario on the agreed Android model in
Chrome and the Telegram WebView. Record the hardware, Android and browser
versions, refresh rate, trace intervals, renderer memory and GPU activity
over a visible run and a background run. Repeat with motion off and through
repeated navigation. Review the budget and attach measured results to the
submitted head.

## Open acceptance items

Physical Android and Telegram WebView performance, actual screen-reader
sessions, device/system text scaling, a complete WCAG 2.2 AA review,
independent review and founder visual approval remain pending. The desktop
Chromium sample uses emulation. This Issue covers the Mini App, while bot
media formats and Telegram edit fallbacks belong to a separate scope.
