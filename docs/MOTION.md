# Parallel Motion System

A shared, optional decorative motion library. Proposed families: Flow (parallel waves), Core (orbital geometry), Mesh (deforming grid), Particles (logo assembly), Pulse (success feedback). Design original abstract visuals, not competitor copies. Silent, monochrome, no living-being imagery.

| Interaction | Proposed duration |
|---|---|
| Tab transition | 220 ms |
| Section entry | 250 ms |
| Press feedback | 120 ms |
| Theme transition | 350 ms |
| Traffic indicator | 500 ms |
| Success pulse | 600 ms |
| Ambient loop | 12–20 seconds |

Use transform/opacity where practical; avoid expensive continuous layout work. Provide static fallbacks, prefers-reduced-motion support, off switch, pause while hidden and battery-aware behavior where available. Never block navigation or simulate live telemetry. Avoid flashing and motion behind dense text. Respect system theme and preserve user selections.

Bot animations: silent loops with static fallback and consistent geometry; media format, size and supported edits must be tested against the Telegram API. Asset source, license and export settings must be recorded. Benchmark on representative low-end Android hardware before approval; exact performance budget is a future design task.
