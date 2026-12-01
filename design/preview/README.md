# ParallelVPN Mini App · PARALLEL-MINIAPP-001

P02 synthetic user scenarios for [Issue #24](https://github.com/Dimash313/ParallelVPN/issues/24),
based on the visual prototype integrated in [PR #6](https://github.com/Dimash313/ParallelVPN/pull/6).

## Run the prototype

From the repository root, with Node 24.22.3:

```sh
npm --prefix design/preview run dev
```

Open <http://127.0.0.1:3000/design/preview/>. The development server listens
only on IPv4 loopback by default. Set `PORT` to choose a different port.
For an isolated LAN session with a test phone, explicitly opt in:

```sh
npm --prefix design/preview run dev -- --lan
```

LAN mode binds all IPv4 interfaces for a temporary development session.
The interface requires no runtime packages. All application data is synthetic.
The preview server provides a static development surface with no authentication.

- **Overview** shows the supplied subscription status, usage snapshot and registered devices. Open the detail screens for subscription dates, traffic allowance, plan examples and payment history.
- **Devices** adds or removes synthetic registrations from five demo slots.
- **Bonuses** shows a personal example invitation link and a separate form to apply `DEMO50` once per session.
- **Help** explains the demo subscription, devices, usage and connection scope.
- **Profile** provides language, appearance and ambient motion controls, plus a session-only demo scenario selector.

Plans and payment history are read-only examples in fictional credits. Use the
scenario selector to explore loading, missing or stale data, unavailable data,
an error with recovery, and the supplied subscription statuses. For
**Read error and recovery**, open an affected screen, then use **Retry**.
**Zero traffic used** shows a measured zero. **Unknown data** shows that
the value is unavailable and hides the meter.

The invitation URL uses the reserved `example.invalid` domain and stays
selectable as text. Share uses the native share sheet when supported, with
clipboard fallback. When clipboard access is unavailable, the app focuses
and selects the full URL for manual copying. The URL wraps at narrow widths
and stays in left-to-right order in Arabic. Sharing the fixture produces
no referral attribution or rewards.

Device and promo changes and the selected scenario reset on reload. Local storage holds appearance,
language and motion preferences. Auto follows an initialized Telegram bridge
when supplied by its host, with system appearance as fallback. The standalone
preview starts in Dark and takes its initial language from the browser, falling
back to English. Arabic uses mirrored layout and localized numbers and dates
with isolated LTR identifiers.

## Preview data adapter

`createFixtureSource()` in `data.mjs` implements the local adapter.
The UI composes it with `createResourceReader()`. An alternative adapter
can supply the same display-shaped methods:

- `read(resource, { scenario, retry, signal })` asynchronously returns
  `{ state, value?, asOf? }`. The resources are `subscription`,
  `traffic`, `devices`, `plans` and `payments`. The supplied states
  are `ready`, `empty`, `unknown`, `stale` and `unavailable`.
  A rejected read becomes `error`. The UI supplies `loading`.
- `mutate(action, payload, { scenario, signal })` supports
  `add` with a device kind, `remove` with a fixture device ID and
  `promo` with a sample code. These actions affect only the local session.

The reader aborts the previous batch during navigation or retry and
discards late results even if an adapter ignores cancellation. The UI
renders the supplied status and values. Subscription lifecycle,
eligibility, attribution, money movement and authorization are outside
this display interface.

## Geometry and motion

The shared motion package prepares fixed scene data on resize. At each frame,
Flow propagates a deformation across its strands, Core perspective-projects
rotating orbits, Mesh sends depth ripples through a grid, and Particles drift
with independent phases, amplitudes and harmonics. The four scenes wrap on an
18-second cycle. Pulse adds a 600 ms light accent to a confirmation while the
message stays stationary.

Only the current visible hero animates. Canvas pixels and topology are bounded,
paths are batched by tone and drawing is capped at 30 Hz. OffscreenCanvas
lets a dedicated worker draw when supported. A local Canvas 2D renderer
preserves each scene at up to 12 Hz, or 10 Hz for Particles, with a
72,000-pixel cap and lighter geometry when the worker is unavailable.
The fallback schedules only its low-rate paints.
Reduced motion and the
saved off setting keep a static pose. The animation pauses when the hero is
offscreen, the document is hidden, or the Battery Status API reports at most
20% charge while unplugged. All art is decorative and silent.

`packages/ui` holds the shared tokens, controls and interface icons.
`packages/branding` records permission for the original logo exports and
how to verify them against the source ZIP.

## Verify

```sh
npm --prefix design/preview ci --ignore-scripts
cd design/preview
./node_modules/.bin/playwright install --only-shell chromium
npm run check
CAPTURE=1 npm test
npm run capture:motion
```

The isolated lock pins Playwright 1.62.1 and its bundled Chromium headless shell
151.0.7922.34 (revision 1234), axe-core 4.11.1 and pngjs 7.0.0.
The lock records integrity and declares Apache-2.0 for Playwright, MPL-2.0
for axe-core, and MIT for pngjs and the optional macOS fsevents.
These tools support development and tests. The app serves none of them.
Playwright installs its pinned FFmpeg build for WebM capture. On Linux, use
`playwright install --with-deps --only-shell chromium` if system libraries are
missing.

The browser suite starts a disposable loopback listener and fails when
mandatory dependencies or the expected browser are missing. Set
`EVIDENCE_DIR` to write captures and results to a separate directory.
The Visual workflow tests the pull request HEAD and uploads artifacts named
for that SHA. Its historic benchmark commit is fetched from the public PR #6
ref during CI only when the commit is missing after the squash merge.
See the [Mini App evidence](evidence/miniapp/README.md) and
the previous [visual foundation evidence](evidence/README.md).
