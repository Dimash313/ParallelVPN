# PARALLEL-VISUAL-002 revision evidence

[CTO assignment](https://github.com/Dimash313/ParallelVPN/issues/4#issuecomment-7321773402)
for [PR #6](https://github.com/Dimash313/ParallelVPN/pull/6). Synchronized
main `2fe817af23308e59d723c9df275f2b57c4cd866e` includes PR #16.
[Issue #15](https://github.com/Dimash313/ParallelVPN/issues/15#issuecomment-7320734844)
records the prior technical PASS and remaining G02 gates at
`b0b38c2fb4bb31cb188f38ab1d09985c12ae3da4`.
The PR records the new exact-HEAD checks and the revision for repeat audit.

## Artifacts

| Screen | Capture |
| --- | --- |
| Bonuses, Dark, Russian desktop | [Screenshot](dark-bonuses-ru.png) |
| Bonuses, Light, Arabic RTL mobile | [Screenshot](light-bonuses-ar.png) |
| Overview, Dark, Russian desktop | [Screenshot](dark-overview-ru.png) |
| Overview, Light, English mobile | [Screenshot](light-overview-en.png) |
| Devices, Dark, Arabic RTL mobile | [Screenshot](rtl-devices-ar.png) |
| Static overview, Light, Arabic RTL mobile | [Screenshot](rtl-motion-off-ar.png) |

[Flow](flow.webm) · [Core](core.webm) · [Mesh](mesh.webm) ·
[Particles](particles.webm) · [Pulse](pulse.webm)

The committed motion clips show the worker path and are silent.
Visual CI captures all five families and the current screens at PR HEAD.

## Checks

- The Bonuses layout exposes a selectable, left-to-right URL with a reserved
  domain and localized demo labeling. All 24 Bonuses layout combinations
  cover RU, EN, AR and dark/light at desktop, mobile, 320 px and 320 px with
  200% root text. The promo input remains separately labeled.
- Chromium tests the actual clipboard and mocks Web Share support, payload,
  cancellation, rejection and feature absence. It tests manual selection
  when clipboard access is declined or unavailable, and verifies that no
  request leaves the preview origin. The mocked share flow contacts no app.
- The motion tests verify all four ambient families with the worker and
  fallback renderers. Pulse remains a separate 600 ms confirmation accent.
  Geometry and browser tests cover seamless phases, lower fallback work,
  pause, static modes, and canvas disposal.
- [Chromium results](chromium.json) include the accessibility scans and
  contrast samples. [Manual checklist](manual.md) covers device,
  accessibility and locale checks still required on real devices.
- The original task ZIP and six brand exports were verified again for this
  revision. [Source and publication permission](../../../packages/branding/README.md)
  explains how to repeat the check and access the original for review.

## Reproduce the before and after benchmark

Install the pinned tooling as described in the [preview README](../README.md).
In the repository root:

```sh
git worktree add --detach /tmp/parallelvpn-visual002-before b0b38c2fb4bb31cb188f38ab1d09985c12ae3da4
BASELINE_TREE=/tmp/parallelvpn-visual002-before EVIDENCE_DIR=/tmp/parallelvpn-visual002-results \
  npm --prefix design/preview run benchmark
```

[Benchmark JSON](benchmark.json) pairs the revisions on one host using
pinned Chromium, a 360 × 800 viewport, and separate loopback servers.
It compares Overview with motion on and off on the worker path and the
four ambient families with fallback forced on both revisions. CDP
main-thread work and display frame intervals use separate 2.5-second
windows at 4× slowdown. Renderer CPU uses a 1.5-second window at 1×.
The benchmark counts HTTP payloads including worker module requests.
Display intervals measure browser cadence. The fallback paints at up to
12 Hz, or 10 Hz for Particles. This is desktop emulation.

## Observed results

The browser report records 120 layout combinations, including 24 for the
invitation link, and 30 axe scans with zero automatic violations. The
fallback artwork sample at `7f4cd462a7c380574afb41aedebf78b78fb15c12`
covered 192 backgrounds with a minimum sampled text contrast of 5.57:1.
Axe still lists contrast for manual review. Visual CI repeats these checks
and captures on the submitted revision, including the final fallback pacing.

In the local same-run benchmark of the final pacing, idle main-thread work
with fallback forced was:

| Scene | Before (ms / 2.5 s) | After (ms / 2.5 s) |
| --- | ---: | ---: |
| Flow | 167 | 62 |
| Core | 129 | 74 |
| Particles | 165 | 60 |
| Mesh | 133 | 66 |

Display p95 was 16.7–16.8 ms. The Particles sample recorded one long task
and 0.7% of display intervals over 32 ms. The short desktop samples
measure this host and leave the physical-device budgets open.

## Proposed device acceptance budgets

These budgets still require agreement on representative low-end Android
hardware and the test matrix.

| Metric | Proposed target |
| --- | --- |
| Decoded initial route | ≤ 120 KiB |
| p95 display frame interval at 60 Hz | ≤ 24 ms |
| Intervals above 32 ms at 60 Hz | ≤ 2% |
| Long tasks while the scene is visible and idle | 0 per 5 sec |
| Main-thread idle work with visible motion | ≤ 250 ms per 5 sec |
| Renderer CPU with visible motion | ≤ 500 ms per 5 sec |
| Used JS heap at the end of the idle sample | ≤ 12 MiB |
| Hidden, offscreen or low battery when supported | No recurring canvas paint |
| Reduced motion or user override | Static artwork and equivalent controls |
| Twenty repeated tab changes | At most one attached canvas, no paints from disposed scenes, and stable renderer memory |

Physical Android Chrome and Telegram WebView measurements, screen-reader and
system-text checks, independent source and visual review, and founder approval
remain open. Prior revision results and audit dispositions are available
from the linked issue.
