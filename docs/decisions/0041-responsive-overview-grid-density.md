# 0041 — Responsive overview grid density

## Context

The requirements now specify that around 30 games are visible at once on a
1920x1080 computer screen and around 4 games are visible at once on a
smartphone. The previous grid was capped at 1240px and used a 210px minimum
card width with a separate metadata body, so only a handful of tall cards fit
in the viewport. The overlay cards from
[0040 — Playnite-ratio thumbnail cards with metadata overlay](0040-playnite-ratio-thumbnail-cards-with-metadata-overlay.md)
make it possible to substantially increase density while keeping readable
artwork.

## Options

- **Fixed column counts per breakpoint**
  - Pros: exact control over columns at named widths.
  - Cons: brittle across the many viewport widths between breakpoints and
    requires tuning whenever header or search heights change.
- **JavaScript layout measurement**
  - Pros: could compute exact visible card counts and adjust sizes dynamically.
  - Cons: unnecessary complexity, layout-thrashing risk, and worse resilience
    for an intentionally dependency-free static app.
- **CSS Grid `auto-fill` with compact minimum widths and a wider desktop
  container**
  - Pros: pure CSS, fluid across viewports, no layout JavaScript, meets both
    density targets approximately, and keeps existing incremental rendering and
    `content-visibility` untouched.
  - Cons: visible counts vary slightly with viewport height and browser chrome;
    desktop cards are relatively small (~163px wide at 1920px) to fit about
    three rows.

## Decision

Widen the shared header/main/footer container to
`min(1740px, 100% - 2rem)`. The game grid uses
`repeat(auto-fill, minmax(160px, 1fr))` with a `0.75rem` gap, which produces 10
columns at 1920px width and roughly three complete rows (about 30 games) below
the header and search panel on a 1920x1080 display. At `max-width: 560px` the
container keeps `100% - 1.5rem` and the grid switches to
`minmax(140px, 1fr)` with a `0.65rem` gap, yielding two columns and about two
rows (around 4 games) on a typical smartphone; overlay typography scales up
slightly on mobile for readability. Card intrinsic-size estimates are updated
to `160px 213px` to match the 3:4 poster ratio.
