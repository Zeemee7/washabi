# 0038 — Modern dark neon UI design

## Context

The requirements now specify that the game library has a very modern web app UI
with a consistent, thought-through design language using a dark scheme with
bold, neon-like highlight colors. The previous design (see obsolete decision
0015) used a restrained dark editorial theme with a muted wasabi-green accent.
It met the mature-audience and readability goals but no longer matches the
explicit demand for a modern app feel and bold neon highlights. Functionality,
data handling, and architecture remain unchanged.

## Options

- **Keep the restrained dark editorial theme**
  - Pros: no effort; already verified for accessibility and large libraries.
  - Cons: directly contradicts the new requirements for a very modern app UI
    and bold neon-like highlight colors.
- **Adopt a full component framework or CSS library**
  - Pros: ready-made modern components.
  - Cons: adds build tooling and runtime dependencies to an intentionally
    dependency-free static site, and generic components still need heavy
    thematic customization to feel distinctive.
- **Custom design language in plain CSS with neon accents**
  - Pros: zero dependencies and no build step; full control over a coherent
    visual system (near-black layered background, subtle grid and glow,
    wasabi-lime primary plus electric-cyan and magenta accents, sticky glass
    header, rounded surfaces, neon focus rings and card hover glow, monospace
    labels for metadata); keeps all semantic HTML, IDs, rendering, search,
    accessibility, and reduced-motion behavior intact.
  - Cons: more CSS to maintain; neon effects must stay restrained enough to
    keep contrast, readability, and performance acceptable for 5000 games
    (mitigated by using static gradients, box shadows, and no animation
    loops; offscreen `content-visibility` and incremental rendering remain).

## Decision

Adopt a custom modern dark neon design language implemented in plain CSS:
layered near-black background with subtle neon radial glows and a masked grid
overlay, sticky translucent blurred header with a neon gradient divider,
gradient wordmark, neon-lime primary accent (wasabi brand color), electric-cyan
metadata/count highlights, and magenta example badges/accents. Search is
emphasized in a raised panel with a neon focus ring. Game cards use rounded
gradient surfaces, neon border glow on hover, subtle thumbnail zoom, and consistent monospace
chips/labels. (Overview cards no longer show descriptions; see
[0039 — Overview cards omit game descriptions](0039-overview-cards-omit-descriptions.md).)
The placeholder
thumbnail artwork is updated to match. Keep the static framework-free
architecture, semantic HTML structure, element IDs, search and incremental
rendering behaviors, `prefers-reduced-motion` support, and accessible focus
states unchanged.
