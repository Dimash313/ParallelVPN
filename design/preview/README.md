# ParallelVPN Mini App · P02 and subscription builder

P02 synthetic user scenarios for [Issue #24](https://github.com/Dimash313/ParallelVPN/issues/24),
with the configurable subscription direction from
[Issue #28](https://github.com/Dimash313/ParallelVPN/issues/28).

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

- **Overview** shows the supplied subscription status, usage snapshot and registered devices. Open the detail screens for subscription dates, traffic allowance, the subscription builder and payment history.
- **Devices** adds or removes synthetic registrations from five demo slots.
- **Bonuses** shows a personal example invitation link and a separate form to apply `DEMO50` once per session.
- **Help** covers subscription and renewal, demo device registration, usage
  snapshots, connection limits, cancellation and refunds, and privacy and
  account deletion. The native FAQs are available in RU, EN and AR.
  Support and privacy request channels are unavailable in the preview.
- **Profile** provides language, appearance and ambient motion controls.

**Profile → Notifications** explains necessary service and security notices
separately from optional marketing. Marketing starts off with no choice
recorded. Enable and disable are explicit demo choices that survive in-page
navigation and display changes. Reloading starts a new demo choice. Offers
and subscription management remain available with either choice. The
preview keeps the choice in page memory and records no consent or dispatch.

**Configure subscription** offers 30, 90, 180 and 360 days and 1–10 device
slots. Each change updates the selected parameters and requests a display
quote. The regular fixture displays **Not configured** for cost and traffic
allowance until values are supplied. Preview choices reset on reload.
Payment history shows synthetic statuses, dates and reference IDs with
the amounts marked unknown.

### Development scenarios

Launch the local preview with the explicit flag, then open the development
entry. The scenario selector appears in Profile for that entry.

```sh
npm --prefix design/preview run dev -- --dev-scenarios
```

<http://127.0.0.1:3000/design/preview/?mode=development>

**Sample quote display** supplies labeled synthetic test values for
30 days with one device and 90 days with three devices. The other pairs
remain unconfigured. **Stale snapshot** and **Read error and recovery**
exercise quote rejection and retry. The existing traffic, device and
subscription cases are also available from this selector.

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

- `read(resource, { scenario, retry, signal, selection })` asynchronously returns
  `{ state, value?, asOf? }`. The resources are `subscription`,
  `traffic`, `devices`, `quote` and `payments`. The supplied states
  are `ready`, `empty`, `unknown`, `stale` and `unavailable`.
  A rejected read becomes `error`. The UI supplies `loading`.
- The `quote` resource echoes `selection: { days, devices }` with
  `price` as `{ amount, currency }` or `null` and `trafficGb` as a
  number or `null`. A stale response or one for different parameters
  is discarded. The fixture provides display values through exact
  lookup for the two test pairs.
- `mutate(action, payload, { scenario, signal })` supports
  `add` with a device kind, `remove` with a fixture device ID and
  `promo` with a sample code. These actions affect only the local session.

The reader aborts the previous batch during navigation or retry and
discards late results even if an adapter ignores cancellation. The shared
reader validates and copies display fields before Mini App or web cabinet
rendering. Malformed outcomes produce the existing retryable error state.
Unknown values remain absent, explicit zero is displayed, and stale
snapshots retain their date label. Display limits are 80 characters per label,
10 device slots, 100 payment entries and 10⁹ for traffic and sample amounts.
Prices are shown only in the explicit
synthetic quote scenario. Run the required regressions from the repository
root with `node --test --test-isolation=none design/preview/data.test.mjs`.

Subscription lifecycle,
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
Notification coverage includes keyboard selection, reload reset, unchanged
browser storage, no requests on selection and RU/EN/AR reflow in Dark,
Light and Auto.
Help coverage exercises all six FAQs with the keyboard, checks focus and
storage and request isolation, and checks the expanded answers in Dark,
Light and Auto, including 200% text at 320 px.
The Visual workflow tests the pull request HEAD and uploads artifacts named
for that SHA. Its historic benchmark commit is fetched from the public PR #6
ref during CI only when the commit is missing after the squash merge.
See the [Mini App evidence](evidence/miniapp/README.md) and
the previous [visual foundation evidence](evidence/README.md).

### Accessibility evidence

Visual CI writes `axe-node-evidence.json` at the artifact root for Mini App,
under `web/` for Web, and under `admin/` for Admin. These files identify the
commit, browser, axe version and tested tags. Each scan records its route
or screen, locale, requested and resolved theme, viewport and scenario.
The `incomplete` and `violations` arrays contain axe node targets, reasons
and relevant computed colors or ARIA facts. The files contain synthetic
preview observations and omit DOM HTML and form values. Repeated observations
of a node in different scans count separately.

A null `axeMeasurement` leaves contrast unmeasured by axe. A computed text
color or ancestor paint layer describes a contributor to the rendered result.
Gradients, overlays and canvas art may require separate rendered samples.
Web's `lead-contrast.json` records six reduced-motion samples of the public
site lead at 390 px in RU, EN and AR in both themes. It compares opaque text
ink against rendered background pixels across the text rectangles with the ink
temporarily transparent for capture. The sample coordinates are relative to
the hero card. The existing Mini App artwork probes report their own sampled
viewports and phases in `chromium.json`.

Incomplete observations still need review for the affected cases. These
artifacts cover the pinned desktop Chromium matrices and named pixel samples.
Physical devices, Telegram WebView, manual motion and contrast review, and
assistive-technology acceptance remain open.
