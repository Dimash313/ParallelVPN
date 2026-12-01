# ParallelVPN Mini App · PARALLEL-VISUAL-001

Issue [#4](https://github.com/Dimash313/ParallelVPN/issues/4), G02 scope,
based on `80bd5d95165a119f6cbd4f19de89de3a247f676e`.

## Run the prototype

From the repository root, use Node.js with ES module support.

```sh
npm --prefix design/preview run dev
```

Open <http://localhost:3000/design/preview/>. The prototype has no runtime
package installation. Set `PORT` to start on a different port.

- **Overview** shows an explicitly labeled demo subscription, its expiry,
  a fixed traffic snapshot and the number of registered devices.
- **Devices** adds or removes synthetic registrations from five demo slots.
- **Bonuses** copies a synthetic referral code and applies `DEMO50` once per
  session. Returning to Overview shows the adjusted quota.
- **Help** covers the demo subscription, devices, usage and connection scope.
- **Profile** exposes language, appearance and a motion switch.

Device and promo changes reset on reload. Local storage holds only appearance,
language and motion preferences. The prototype performs no account
authentication, VPN connection, access credential generation or payment.

The default theme is Dark. Explicit Dark and Light override Auto.
Auto uses an initialized `Telegram.WebApp` bridge when supplied by the host,
and otherwise follows `prefers-color-scheme`. The standalone preview uses
the browser locale for its first language choice and falls back to English.
Arabic mirrors the layout and localizes numbers and dates while keeping codes
and the Latin product name isolated in LTR.

`packages/ui` holds the shared tokens, controls and interface icons.
`packages/branding` records the authorized archive, checksums and original
exports. `packages/motion` implements Flow, Core, Mesh and Particles as
original canvas geometry, plus a Pulse for form feedback. The app rasterizes
the current artwork at a capped resolution and applies one transform loop.
Static geometry remains visible with motion off or system reduced motion.
The ambient loop pauses on visibility changes and when the Battery Status
API reports low charge with no charger connected. The preview has no audio
tracks or living-being imagery.

## Evidence

The [verification report](evidence/README.md) records browser results,
screenshots, proposed performance budgets and open acceptance items.
