# ParallelVPN Mini App · PARALLEL-VISUAL-002

G02 visual prototype for [Issue #4](https://github.com/Dimash313/ParallelVPN/issues/4)
and the [CTO revision](https://github.com/Dimash313/ParallelVPN/issues/4#issuecomment-7321773402).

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

- **Overview** shows a sample subscription, expiry, a fixed traffic snapshot and registered devices.
- **Devices** adds or removes synthetic registrations from five demo slots.
- **Bonuses** shows a personal example invitation link and a separate form to apply `DEMO50` once per session.
- **Help** explains the demo subscription, devices, usage and connection scope.
- **Profile** provides language, appearance and ambient motion controls.

The invitation URL uses the reserved `example.invalid` domain and stays
selectable as text. Share uses the native share sheet when supported, with
clipboard fallback. When clipboard access is unavailable, the app focuses
and selects the full URL for manual copying. The URL wraps at narrow widths
and stays in left-to-right order in Arabic. Sharing the fixture produces
no referral attribution or rewards.

Device and promo changes reset on reload. Local storage holds appearance,
language and motion preferences. Auto follows an initialized Telegram bridge
when supplied by its host, with system appearance as fallback. The standalone
preview starts in Dark and takes its initial language from the browser, falling
back to English. Arabic uses mirrored layout and localized numbers and dates
with isolated LTR identifiers.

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
for that SHA. See the [evidence report](evidence/README.md) for comparison
commands, results and open acceptance items.
