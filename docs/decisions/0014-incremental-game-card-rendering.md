# 0014 — Incremental game card rendering for large libraries

## Context

The requirements now say the game library must handle up to 5000 games
smoothly, and the previously fixed three-game sample list is no longer part
of the requirements. The frontend renders all matching games as DOM cards on
load and on every search keystroke. Creating up to 5000 cards with thumbnails
in one synchronous pass would block the main thread, and rebuilding the whole
list on each keystroke would make search feel sluggish.

## Options

- **Pagination / explicit "Load more"**
  - Pros: simple and keeps the DOM small; predictable.
  - Cons: adds clicks/clicks-like friction for browsing and search results;
    less pleasant than continuous scrolling for a game stash.
- **Full virtualized grid (positioned windows of cards)**
  - Pros: constant DOM node count even for very large libraries; very fast
    with tens of thousands of items.
  - Cons: significantly more code to measure card sizes, reposition items, and
    keep grid layout, keyboard navigation, and responsive breakpoints correct.
- **Incremental batches triggered by an IntersectionObserver sentinel**
  - Pros: first paint is immediate; only ~60 cards are created at a time;
    smaller DOM than rendering everything at once for typical use; no
    dependencies or framework; works with the existing grid and accessibility.
  - Cons: DOM eventually contains all rendered cards if the user scrolls
    through the entire library; mitigated with CSS `content-visibility: auto`
    and lazy-loaded images.
- **Third-party virtualized list library**
  - Pros: off-the-shelf windowing.
  - Cons: adds a bundler/runtime dependency to an intentionally dependency-free
    static site and still needs custom card layout integration.

## Decision

Keep the dependency-free static app and render matching games incrementally in
batches of 60 cards. A sentinel element after the grid is observed with
`IntersectionObserver` (with an 800px root margin and a fallback that renders
all batches when unsupported) and appends the next batch as it approaches the
viewport. Search input rendering is debounced by 100ms, thumbnails remain
`loading="lazy"`/`decoding="async"`, and offscreen cards use
`content-visibility: auto` with an intrinsic-size placeholder. The live count
and "No matches" state update from the filtered in-memory list immediately.
Revisit true virtualization only if the library grows far beyond the current
5000-game target.

> **Update:** When the library is empty, three marked example games are shown
> and filtered like real games; see
> [0016 — Example games for an empty library](0016-example-games-for-empty-library.md).
