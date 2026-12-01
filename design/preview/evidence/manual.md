# G02 manual acceptance checklist

Use the exact submitted head. Record tester, SHA, date, device, OS,
browser/WebView version, refresh rate, locale, appearance and motion settings.
Attach observations or captures for each test. Design + Frontend own these
checks. Independent review and founder visual approval follow.

## Accessibility and localization

1. On desktop, use only the keyboard. Use the skip link, switch tabs with arrow
   keys and Enter or Space, open and dismiss both device dialogs, and confirm
   focus returns visibly. Scroll on narrow mobile and check that sticky
   navigation does not obscure the active element.
2. Repeat the principal flows with an actual screen reader, such as NVDA with
   Chrome and TalkBack on Android. Listen for the active tab, heading hierarchy,
   meter value, dialog name, invalid promo result and success announcement.
   Check focus recovery after removing the last device.
   On Bonuses, check Copy and Share in a context with native share,
   then without it. Cancel the share sheet and check there is no clipboard
   side effect. With clipboard access denied, check focus and full selection
   of the left-to-right URL at 320 px with Arabic text. Apply the separate
   demo promo only after completing the invitation actions.
3. Set system text size and browser zoom to 200% where supported. Use the
   smallest agreed mobile layout. Check labels, controls, status text, dialogs
   and focus at the bottom edge. Check reflow without horizontal scrolling.
4. Open all five views in RU, EN and AR. Confirm mirrored navigation and
   controls, logical keyboard direction, localized date/number formats, and
   correct reading order for Latin identifiers in Arabic. Ask a fluent Arabic
   reviewer to check wording and pronunciation on the chosen screen reader.
5. Watch one full scene loop in each theme and inspect the lowest-contrast
   moment by the title, date, promo code and actions. Inspect focus indicators
   against their adjacent colors and repeat with forced colors if supported.
6. Check motion on, user off, system reduced motion and the visual focus
   indicator during transitions. Confirm the same actions and messages in
   each state. Inspect Pulse against both surfaces at its brightest point.

## Physical Android performance

1. Agree a representative low-end Android handset and budgets with the
   founder. Record CPU, memory, OS, display refresh, battery and thermal
   conditions. Record the actual Chrome and Telegram WebView versions.
2. Run the same exact prototype on the device in Chrome and an authorized
   Telegram Mini App test host. Use a trusted isolated test network if LAN
   access is needed. Keep fixtures synthetic.
3. Record a trace for a complete Flow/Core/Mesh/Particles loop and Pulse with
   motion on and off. Record frame intervals, frames over 32 ms normalized to
   a 60 Hz display, main-thread task duration, peak renderer/JS memory, canvas
   dimensions and initial bytes. Repeat runs and report the spread.
4. Check two foreground idle periods, a background period and resumption.
   Verify no repeated canvas drawing while backgrounded. Repeat 20 tab
   changes, guarded by measured frame intervals and memory recovery.
5. Enter results against the agreed thresholds with evidence. Record
   independent verdict and founder visual approval as separate entries.

## Recorded in this revision

Desktop Chromium checks cover keyboard/focus, UI semantics, layout reflow
with a simulated 200% root text size, RTL, static poses and paint counters.
Chromium screenshots and sampled artwork contrast provide visual evidence.
Physical Android, Telegram WebView, system text scaling and actual
screen-reader sessions remain pending. Founder visual approval is pending.
