# 0047 — Game detail view as an accessible modal dialog

## Context

The requirements now state that clicking a game shows all available metadata in
a detail view. The overview cards intentionally show only thumbnail, title,
release year, critic score, and source libraries (see
[0039 — Overview cards omit game descriptions](0039-overview-cards-omit-descriptions.md)
and
[0040 — Playnite-ratio thumbnail cards with metadata overlay](0040-playnite-ratio-thumbnail-cards-with-metadata-overlay.md)).
The remaining metadata — description, date added, store links, completion
status, and categories — is already loaded in the browser as part of
`data/games.json`, so the detail view needs no new server endpoint or data
format change.

## Options

- **Dedicated detail page or route per game**
  - Pros: shareable and bookmarkable URLs; back button navigates naturally.
  - Cons: requires routing or server-side handling, a full page reload or
    history state management, and re-fetching the library; loses the overview
    scroll position and filter/sort context unless URLs encode all of them.
- **Expand a card inline**
  - Pros: minimal code; keeps the grid context.
  - Cons: disrupts the dense responsive grid, makes card ratios inconsistent,
    and cannot comfortably present long descriptions and link lists on
    smartphones.
- **Modal detail dialog rendered from the in-memory game object**
  - Pros: preserves grid scroll, search, filters, and sorting; no server or
    schema changes; works with the existing framework-free frontend and
    already-available metadata; a native `<dialog>` provides modal semantics,
    focus containment, Escape handling, and a backdrop for free.
  - Cons: no directly shareable URL for a specific game; the browser's
    back button does not close the detail view. Both are acceptable because
    requirement is an in-page detail view, not deep links.

## Decision

Clicking a card (or activating its full-card button with keyboard) opens a
single native `<dialog>` element in `index.html` populated dynamically by
`renderGameDetail` in `app.js` from the in-memory game object. The overview
stays untouched behind the modal, so search, filters, sorting, and scroll
position are preserved.

The dialog is entered through a full-card, transparent `<button>` with an
accessible "View details for …" label and `aria-haspopup="dialog"`, keeping the
existing poster markup and overlay intact. The dialog is labelled by the game
title, has a visible close button, closes on Escape or a backdrop click, locks
body scrolling while open, and restores focus to the triggering card when
closed.

The detail view shows the cover, example badge (when applicable), title,
description, release year, critic score, completion status, date added (UTC,
formatted), source libraries, categories, and store links. Visible fields use
explicit fallbacks such as "Unknown", "Not rated", and "None" when metadata is
missing. Store links open in a new tab with `noopener noreferrer` and only
`http:`/`https:` URLs are rendered. The layout is two columns on larger screens
and stacks vertically on narrow screens, using the existing dark neon design
language and reduced-motion rules. No backend, sync, or data-schema changes
are required.
