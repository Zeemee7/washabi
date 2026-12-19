> **Obsolete:** Superseded by
> [0038 — Modern dark neon UI design](../0038-modern-dark-neon-ui.md).
> The requirements now demand a very modern web app UI with a consistent design
> language and bold, neon-like highlight colors, so the restrained editorial
> accent was replaced by a bolder neon-accented design.

# 0015 — Refined dark design for mature gamers

## Context

The requirements changed the target audience from “nerdy gamers” to mature
gamers with a serious interest in gaming and a large game library. The existing
interface (see obsolete decision 0005) used a playful retro-terminal theme:
monospace typography, a green grid background, glow effects, and informal copy
such as “Game stash” and “made for nerdy gamers”. That presentation now
mismatches the audience and feels less appropriate for browsing a large,
carefully maintained collection. Functionality, architecture, and accessibility
requirements remain unchanged.

## Options

- **Keep the retro-terminal theme**
  - Pros: no implementation effort; already tested.
  - Cons: playful/informal tone conflicts with the serious, mature audience;
    monospace typography and visual noise scale poorly for a large library.
- **Return to a neutral light theme**
  - Pros: broadly approachable and calm.
  - Cons: discards the existing dark identity and wasabi-green brand accent;
    feels generic rather than curated.
- **Refined dark editorial theme with restrained wasabi accent**
  - Pros: calm, understated, and readable for long browsing sessions; system
    sans-serif typography and subtle surfaces put game cover art first;
    slightly denser grid suits large libraries; zero dependencies and no font
    downloads; retains dark identity and brand accent at low visual intensity.
  - Cons: requires a CSS and copy refresh; less visually distinctive than a
    strongly themed design, which is acceptable for this audience.

## Decision

Adopt a refined dark theme with a restrained wasabi-green accent, system
sans-serif typography, subtle borders and shadows, a slightly denser responsive
grid, and neutral professional copy (“Personal game library”, “Library”,
“Search by title…”, “No games match your search.”, “Your library is empty.”).
Game counts use locale-aware number formatting for large libraries. Keep the
semantic HTML, all IDs and behaviors, accessibility safeguards, wasabi logo,
and the dependency-free static architecture unchanged.
