> **Obsolete:** Superseded by
> [0037 — Normalized title search with stop words and quoted phrases](../0037-normalized-title-search.md).
> The requirements replaced fuzzy subsequence matching with case-insensitive
> title matching that only considers letters and digits and ignores articles
> and coordinating conjunctions unless quoted.

# 0004 — Client-side fuzzy title search

## Context

The user must be able to fuzzy-search the game library by title, with only
matching games displayed. The library is small, static, and already loaded
into the browser as a JSON array, so search does not need a server round-trip.

## Options

- **Server-side search endpoint**
  - Pros: scales to large libraries and can use index-backed querying.
  - Cons: requires a backend, which the static architecture intentionally
    avoids; pointless for three games.
- **Third-party fuzzy-search library (e.g. Fuse.js)**
  - Pros: relevance ranking and typo tolerance out of the box.
  - Cons: external dependency and asset loading for a small need; ranking is
    unnecessary when only matching titles are shown.
- **Custom case-insensitive subsequence matching in vanilla JavaScript**
  - Pros: no dependencies, deterministic, simple to understand, ignores case
    and whitespace so `"dune2"` matches `"Dune 2"` and `"g3"` matches
    `"Goblins 3"`.
  - Cons: no typo correction or relevance scoring; acceptable for exact
    character-order fuzzy matching.

## Decision

Filter games client-side in `app.js` as the user types, matching the normalized
title with a case-insensitive subsequence check (`matchesQuery`). The count and
an empty-state message update live, and all games return when the query is
empty. Revisit this if the library grows large or typo tolerance becomes a
requirement.


> **Update:** The library may now contain up to 5000 games. Search stays
> client-side because filtering an in-memory list is cheap; rendering of
> results is incremental and debounced (see
> [0014 — Incremental game card rendering](../0014-incremental-game-card-rendering.md)).
