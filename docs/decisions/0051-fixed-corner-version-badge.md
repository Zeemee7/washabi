# 0051 — Keep the release version visible in a fixed viewport corner

## Context

The requirements now state that Washabi's release version must be shown as
subtle information that is visible without scrolling. Previously the version
was displayed in the normal site footer ([0050](0050-version-in-footer-via-version-endpoint.md)),
which only appears after scrolling past the entire game grid, so it is not
visible on initial load in a large library. The version still comes from
`GET /api/version`, baked into the release server image
([0049](0049-build-release-image-with-version.md)).

## Options

- **Keep the version in the normal page footer**
  - Pros: no layout side effects; part of the existing footer landmark.
  - Cons: not visible without scrolling once the library fills the viewport.
- **Move the version into the sticky header**
  - Pros: visible without scrolling, never overlaps content.
  - Cons: competes with the brand on narrow screens, where the long release
    version (`YYYYMMDD.HHMMSS.0.0`) crowds or wraps the header, and draws more
    attention than subtle information should.
- **Show the version as a fixed badge in the bottom-right viewport corner**
  - Pros: visible without scrolling on desktop and mobile regardless of
    library size; keeps the header untouched; small, muted, reduced-opacity
    pill stays unobtrusive; `pointer-events: none` prevents blocking card
    clicks; respects mobile safe-area insets.
  - Cons: floats over the bottom-right corner of the content while scrolling,
    although it is tiny and non-interactive.

## Decision

The `#app-version` element remains a hidden paragraph in the site footer
markup, but `.app-version` positions it fixed to the bottom-right corner of the
viewport with a small translucent blurred pill, muted monospace text, and
`opacity: 0.65`. It respects `env(safe-area-inset-*)`, ignores pointer events,
and stays hidden until the version is successfully loaded from
`GET /api/version` (and on fetch failure), so an unavailable version never
distracts from the library.
