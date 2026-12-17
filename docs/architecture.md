# Architecture

## Overview

washabi is a small static web application that presents a single user's game
library in the browser. There is no backend application logic, database, or
authentication. The library data in `data/games.json` is kept in sync with the
user's Playnite library by an offline command-line tool that consumes a
Playnite JSON export.

## Actors

- **Single user** — opens the site in a web browser and views the game
  library. No login is required. The same user exports the Playnite library and
  runs the sync command when games change.
- **Playnite** — the user's desktop game library manager; its game dataset is
  the authoritative source for the washabi library.

## Systems and components

```
Playnite (Windows desktop)
  └── playnite/ ExportWashabi.psm1 + extension.yaml
        └── exports game dataset to a JSON file

Sync CLI (scripts/sync_playnite.py, Python standard library)
  └── reads the Playnite JSON export
  └── maps metadata, adds/updates/removes games, atomically writes data/games.json

Browser
  └── washabi web app (static files)
        ├── index.html        page shell and semantic structure
        ├── styles.css        responsive dark terminal-inspired gamer theme
        ├── app.js            fetches data, renders game cards, fuzzy search, error state
        ├── assets/logo.svg   stylized wasabi root logo
        ├── data/games.json   game library data (sync output)
        └── scripts/sync_playnite.py  offline Playnite sync tool

Static file server (e.g. python3 -m http.server)
  └── serves the repository root over HTTP
```

### Frontend

- **Technology:** HTML5, CSS3, vanilla JavaScript (native ES modules).
- **Rendering:** `app.js` fetches `data/games.json` on load and renders one
  card per game into a responsive CSS grid. A loading/error status message is
  shown if fetching fails. Optional metadata (genre, year, description) is
  omitted on the card when absent instead of rendering placeholders.
- **Search:** a labeled search input filters the in-memory game list live by
  title using case-insensitive subsequence (fuzzy) matching. The count shows
  the number of visible games, and an empty-state message appears when no
  titles match.
- **Accessibility:** semantic landmarks (`header`, `main`, `footer`), an
  `h1`–`h3` heading hierarchy, live status announcements, visible focus
  support via native controls, and reduced-motion handling.
- **Design:** dark retro-terminal theme aimed at nerdy gamers — wasabi-green
  accents on a near-black grid background, system monospace typography,
  glowing card hover, stylized wasabi root SVG logo, and gamer-oriented copy
  with a fuzzy-search hint. The card grid reflows on small screens, and
  contrast, focus visibility, and reduced-motion preferences are preserved.

### Playnite synchronization

- **Playnite exporter:** `playnite/` is a small Playnite script extension
  that adds an "Export library for washabi" entry to Playnite's Extensions
  menu. It writes the library as a JSON document containing a `games` array
  with each game's name, description, genres, and release date.
- **Sync CLI:** `scripts/sync_playnite.py` (Python standard library only) is
  run by the user with the exported JSON file:
  `python3 scripts/sync_playnite.py playnite-library.json`. It accepts
  `{ "games": [...] }` or a bare array, with case-insensitive field names, so
  other Playnite JSON exporters can also be used.
- **Sync semantics:** the Playnite dataset is authoritative and the sync is a
  full replacement of `data/games.json`. Games only in Playnite are added,
  games only in the old washabi file are removed, and metadata of retained
  games is updated from Playnite. The CLI reports added/updated/removed titles.
- **Metadata mapping:** title from `Name`; `id` from a lowercase ASCII slug
  of the title (with numeric suffixes for duplicates); description from HTML
  `Description` stripped to plain text; `genre` from one or more Playnite
  genres joined with `", "`; `year` from `ReleaseDate` (or `ReleaseYear`).
  Missing optional metadata becomes `""` or `null`. Games are sorted
  case-insensitively by title.
- **Safety:** input is validated before writing. Malformed input or a game
  without a title causes a non-zero exit and leaves the existing library
  untouched. Output is written via a temporary file and atomic replace so the
  served JSON is never partially written.

### Data

- **Storage:** a single static JSON file, `data/games.json`, containing a
  `games` array. Fields per game: `id`, `title`, `genre`, `year`,
  `description` (genre and description may be empty and year may be null when
  Playnite does not provide them).
- **Current contents:** Doom, Dune 2, Goblins 3.
- **Source of truth:** the user's Playnite library (via JSON export), applied
  by `scripts/sync_playnite.py`.

### Hosting and repository automation

- The repository is hosted on GitHub. Any static HTTP server can serve the
  repository root; the README documents `python3 -m http.server 8000` for
  local use.
- `.github/dependabot.yml` configures GitHub Dependabot to check the
  `github-actions` and `pip` ecosystems weekly for dependency updates.

## Security

- Exactly one user; no authentication is implemented by design.
- The app is read-only and serves non-sensitive data. It is intended for
  local or otherwise private hosting; if exposed publicly, access control
  should be added via a reverse proxy or an authenticated backend.
- The sync CLI runs locally against a file exported by Playnite; it opens no
  network ports and requires no credentials. `data/games.json` is written
  atomically and untrusted descriptions are converted to plain text for
  `textContent` rendering.

## Testing

- `tests/test_app.py` uses Python's standard-library `unittest` and
  `http.server` to start a temporary server and verify that the required games
  are present with complete fields and that the page and static assets are
  served without authentication.
- `tests/test_sync_playnite.py` verifies Playnite sync behavior: adding,
  updating, and removing games, metadata normalization (HTML descriptions,
  genres, release years, slugs), input formats, duplicate slugs, atomic
  failure on invalid input, and the CLI report.

## Relationships to decisions

- [0001 — Static web app without a framework](decisions/0001-static-web-app-without-framework.md)
- [0002 — JSON file as game data source](decisions/0002-json-file-as-data-source.md)
- [0003 — No authentication for a single user](decisions/0003-no-authentication.md)
- [0004 — Client-side fuzzy title search](decisions/0004-client-side-fuzzy-title-search.md)
- [0005 — Retro terminal design and gamer-oriented language](decisions/0005-retro-terminal-design-for-nerdy-gamers.md)
- [0006 — Dependabot for dependency updates](decisions/0006-dependabot-for-dependency-updates.md)
- [0007 — Playnite sync via offline JSON export](decisions/0007-playnite-sync-via-offline-json-export.md)
- [0008 — Playnite metadata mapping and full-replacement sync](decisions/0008-playnite-metadata-mapping.md)
