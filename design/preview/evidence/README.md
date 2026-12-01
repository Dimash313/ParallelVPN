# PARALLEL-VISUAL-001 revision evidence

[Issue #4](https://github.com/Dimash313/ParallelVPN/issues/4),
[CTO assignment](https://github.com/Dimash313/ParallelVPN/issues/4#issuecomment-7319382429)
and [VIS-01–05 audit](https://github.com/Dimash313/ParallelVPN/issues/7#issuecomment-7314239308).
Synchronized main: `5344ba446bad2428c480a1059aad2f1e8947ef0e`, including
the engineering integration at `8296ba4e1cadb610d8605dbdaa5a4b53855b885e`.
The [draft PR](https://github.com/Dimash313/ParallelVPN/pull/6) records the
submitted head and the exact-head Visual CI results. The committed example
reports identify the implementation revision used to capture them.

## Artifacts

| Scene | Screenshots | Motion preview |
| --- | --- | --- |
| Flow | [Dark RU desktop](dark-overview-ru.png), [Light EN mobile](light-overview-en.png) | [WebM](flow.webm) |
| Core | [Dark AR RTL mobile, visible keyboard focus](rtl-devices-ar.png) | [WebM](core.webm) |
| Mesh | Help in Light | [WebM](mesh.webm) |
| Particles | Bonuses in Dark | [WebM](particles.webm) |
| Pulse | Successful demo promo | [WebM](pulse.webm) |
| Static Flow | [Light AR RTL, user motion off after reload](rtl-motion-off-ar.png) | — |

The first four WebMs record a full live loop from the prototype. Pulse
records the glow triggered by entering `DEMO50`. All clips are silent.

## Audit disposition

| ID | Revision evidence | Remaining gate |
| --- | --- | --- |
| VIS-01 | Same-browser comparison against the original PR head, motion on and off for all four scenes, documented target budgets and physical-device protocol. [Benchmark](benchmark.json) | Approval of budgets and actual low-end Android Chrome and Telegram WebView measurements. |
| VIS-02 | Layout and axe matrix, keyboard and focus assertions, bounded artwork contrast measured across render phases, pause and reduced-motion assertions, working-interface captures. [Chromium report](chromium.json) | Full manual accessibility review including screen readers and system scaling, locale validation on device, and founder visual approval. [Checklist](manual.md) |
| VIS-03 | Isolated npm lock, required axe and the pinned Chromium headless shell, read-only exact-HEAD workflow with captures and result files. [Visual workflow](../../../.github/workflows/visual.yml) | Independent re-review of the submitted SHA. |
| VIS-04 | Original attachment opened and verified. Six logo exports match the source ZIP byte-for-byte. Project permission is recorded with the source hash and verification command. [Provenance](../../../packages/branding/README.md) | Reviewer needs access to the original attachment and permission record to independently confirm provenance. |
| VIS-05 | IPv4 loopback default, verified by the browser suite. Explicit `--lan` for temporary isolated development. [Run instructions](../README.md) | Ready for re-review. |

## Reproduce the emulated comparison

With the locked tooling installed as in the [preview README](../README.md),
run from the repository root:

```sh
git worktree add --detach /tmp/parallelvpn-visual-baseline 3240d34d746c1496e7a79b735bbe55eaffd3a149
BASELINE_TREE=/tmp/parallelvpn-visual-baseline EVIDENCE_DIR=/tmp/parallelvpn-visual-results \
  npm --prefix design/preview run benchmark
```

The script serves both revisions from separate disposable loopback listeners.
Each row uses a 360 × 800 mobile viewport, Chromium headless shell 151 and
4× CDP CPU throttling. Each foreground idle sample measures 2.5 seconds
of CDP main-thread tasks and JS heap without polling frames. A separate
2.5-second sample measures display intervals with `requestAnimationFrame`
and counts long tasks. The motion-off comparison uses system reduced motion
on both revisions. Frame intervals measure the browser display cadence.
The candidate caps canvas geometry paints at 30 Hz with OffscreenCanvas and
at 20 Hz on its Canvas 2D fallback. The server counts payloads including
worker module requests. The benchmark measures renderer process CPU, including
worker work, in a separate 1.5-second sample with CPU slowdown disabled.
Chromium, runner OS, fonts, CPU and cache conditions can affect results. CDP
throttling and desktop worker scheduling provide an emulation sample.

## Proposed device acceptance budgets

These are proposed review thresholds. The representative low-end Android
handset, environment and thresholds still require agreement. See the
[manual checklist](manual.md) for the device protocol.

| Metric | Proposed target |
| --- | --- |
| Decoded initial route | ≤ 120 KiB |
| 95th-percentile display frame interval at 60 Hz | ≤ 24 ms |
| Intervals above 32 ms at 60 Hz | ≤ 2% |
| Long tasks while a scene is visible and idle | 0 per 5 sec |
| Main-thread task duration while visible and idle | ≤ 250 ms per 5 sec |
| Renderer process CPU while visible and idle | ≤ 500 ms per 5 sec |
| Used JS heap at end of idle sample | ≤ 12 MiB |
| Hidden, offscreen or low battery when supported | No repeated canvas paints |
| Reduced motion or user override | Static artwork and equivalent controls |
| Twenty repeated tab changes | One attached canvas at most, no draws from disposed scenes, renderer memory stabilizes |

The Chrome and Telegram WebView measurements, exact-device review and founder
sign-off remain pending. Bot artwork and Telegram bot-media checks are outside
this Mini App revision.
