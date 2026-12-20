# 0009 — Thumbnails as static files with placeholder fallback

## Context

The requirements now define each game's metadata as title, description, and
thumbnail. Previously Washabi only stored title, genre, year, and description.
Playnite stores game cover art as database image files or remote URLs. The web
app is static and must work when a game has no cover image at all.

## Options

- **Embed thumbnails as base64 in `data/games.json`**
  - Pros: a single data request; no separate asset folder.
  - Cons: bloats the JSON, prevents browser image caching and lazy loading, and
    makes diffs and repository storage inefficient.
- **Store only remote cover URLs**
  - Pros: no image files in the repository.
  - Cons: depends on third-party availability, can break links, and many
    Playnite covers are local database files rather than public URLs.
- **Store copied image files in `data/thumbnails/` with a static placeholder**
  - Pros: works offline with the static site, browser caching and lazy loading
    work naturally, Playnite local covers are self-contained, and the fallback
    guarantees every card displays a thumbnail. Stale files can be pruned in
    the same atomic sync that replaces the library.
  - Cons: adds binary/SVG assets to the repository and requires the sync tool
    to manage file copies and cleanup.

## Decision

Store thumbnails as static files in `data/thumbnails/`, referenced from
`data/games.json` relative to the JSON file (`thumbnails/<game-id>.<ext>`).
The sync CLI resolves local cover files relative to the Playnite export,
copies them under the slug-based game ID, passes through `http(s)` and
`data:image/` URLs, and removes stale thumbnail files during the atomic
library replacement. Missing, invalid, or unsupported thumbnails fall back to
`../assets/thumbnail-placeholder.svg`. The frontend resolves thumbnail paths
against the `data/games.json` URL, renders them as lazy-loaded 3:4 card
posters, and swaps to the placeholder on load errors. Release year and
source libraries are separate required metadata, see
[0031](obsolete/0031-game-metadata-schema.md).

> **Update:** Generated thumbnail files under `data/thumbnails/` are no longer
> part of the repository; see
> [0017 — Keep game data out of the repository](0017-keep-game-data-out-of-repository.md).
