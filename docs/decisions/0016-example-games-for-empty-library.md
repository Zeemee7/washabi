# 0016 — Example games for an empty library

## Context

The requirements now ask an empty game library to display the example games
"Doom", "Dune 2", and "Goblins 3", visibly marked as examples, until real
games are synchronized from Playnite. Because the repository must not contain
the user's game list or metadata, a freshly built site has no `data/games.json`
at all.

## Options

- **Bundle example data as `data/games.json` and thumbnails in the repository**
  - Pros: reuses the normal rendering path without special casing.
  - Cons: conflicts with the requirement that game data and metadata are not
    part of the repository; the file would have to be distinguished from a
    real library and removed on first sync.
- **Generate the examples in the sync script / server**
  - Pros: keeps the frontend simple.
  - Cons: the sync script runs in CI, not for a local static server, and the
    deployed site must still show examples when no data has ever been synced;
    there is no server runtime to generate anything.
- **Define examples in the frontend when the library is empty or missing**
  - Pros: works in every deployment (including a fresh Docker image or local
    static server), keeps the repository free of game metadata, no backend
    needed, and examples automatically disappear as soon as real games are
    loaded.
  - Cons: example titles and descriptions live in `app.js`; a missing
    `data/games.json` must be handled explicitly instead of being an error.

## Decision

Keep a small `EXAMPLE_GAMES` constant in `app.js` with the three required
titles, descriptions, release years, and source libraries, using the shared
placeholder thumbnail. When `data/games.json` returns 404 or contains an empty `games`
array, the frontend renders these games with an "Example" badge on every card
and a notice explaining that they will be replaced by synchronized games.
Search and counts operate on the examples like on a real library. A missing
library is treated as empty, while other HTTP, network, or malformed-JSON
failures still show an error. As soon as a non-empty library is loaded, the
examples and notice are not rendered.
