> **Obsolete:** Superseded by
> [0015 — Refined dark design for mature gamers](0015-refined-dark-design-for-mature-gamers.md),
> which was itself superseded by
> [0038 — Modern dark neon UI design](../0038-modern-dark-neon-ui.md).
> The requirements changed the target audience from nerdy gamers to mature
> gamers with a serious interest in gaming and a large game library, so the
> playful retro-terminal aesthetic and informal copy no longer fit.

# 0005 — Retro terminal design and gamer-oriented language

## Context

The requirements now state that the target audience for the design and language
is nerdy gamers. The existing interface used a neutral, light, friendly theme
with generic copy (“My game library”, “Games”, “Search games”). The change
affects presentation and wording only, not functionality or architecture.

## Options

- **Keep the neutral light theme**
  - Pros: already implemented, broadly approachable, no visual risk.
  - Cons: ignores the stated target audience; the product feels generic.
- **Heavy skeuomorphic arcade theme (pixel fonts, animations, sound, CRT scanlines)**
  - Pros: strong thematic identity.
  - Cons: external font assets or large downloads, visual noise, weaker
    readability and accessibility, extra complexity for little benefit.
- **Dark terminal/retro-arcade theme with monospace typography and gamer copy**
  - Pros: clearly speaks to nerdy gamers; zero dependencies using system
    monospace fonts and CSS only; preserves readability, contrast, keyboard
    focus, live regions, and reduced-motion support; fits the wasabi-green
    brand accent.
  - Cons: darker aesthetic is more specific; copy is slightly informal, so
    error messages must stay clear and useful.

## Decision

Adopt a dark, terminal-inspired retro theme: deep green-black background with
a subtle grid and glow, wasabi-green accents, monospace typography, sharp
corners, and gamer/terminal-oriented copy (“Game stash”, “Search the stash”,
fuzzy-search hint, playful empty state and footer). Keep the semantic HTML,
all existing IDs and behaviors, accessibility safeguards, and the
framework-free static architecture unchanged.
