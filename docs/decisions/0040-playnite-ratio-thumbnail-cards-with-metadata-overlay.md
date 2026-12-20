# 0040 — Playnite-ratio thumbnail cards with metadata overlay

## Context

The requirements now state that the thumbnail keeps more or less the aspect
ratio of usual Playnite thumbnails (3:4 cover art) and that any additional
information for a game is shown on a semi-transparent overlay at the bottom of
the thumbnail so the ratio stays the same. Previously each card stacked a
separate body with title, release year, and source libraries below the
thumbnail, making the card taller than the poster and diluting the cover-art
focus.

## Options

- **Keep the separate card body below the thumbnail**
  - Pros: no markup change; metadata never obscures artwork.
  - Cons: directly violates the new overlay requirement and makes cards much
    taller, reducing how many games fit on screen.
- **Overlay the metadata at the bottom of a fixed-ratio poster card**
  - Pros: the whole card keeps the Playnite 3:4 cover ratio; cover art stays the
    dominant visual; metadata remains visible and readable on a dark
    semi-transparent panel; removes the extra card body and shortens cards.
  - Cons: the overlay covers part of the artwork on short cards; requires
    compact typography and clamping very long titles.
- **Letterbox the original thumbnail and place metadata in a fixed footer**
  - Pros: no artwork is obscured.
  - Cons: reintroduces a non-thumbnail region, breaks the requested overlay
    behavior, and produces awkward empty bars for differently shaped images.

## Decision

Render each overview card as a `3 / 4` aspect-ratio poster. The thumbnail fills
the whole card (`object-fit: cover`), and a `.game-card-overlay` panel is
anchored to the bottom with a semi-transparent dark background
(`rgba(7, 8, 12, 0.8)`) and backdrop blur. The overlay contains the optional
"Example" badge, the title (clamped to two lines), release year, and source
library chips. `createGameCard` in `app.js` builds the overlay instead of the
former `.game-card-body`; descriptions remain omitted, and lazy loading,
empty `alt` text (the title follows in the same card), placeholder fallback,
and `content-visibility` behavior are unchanged.
