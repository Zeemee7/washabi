# Architecture

## Overview

washabi is a small static web application that presents a single user's game
library in the browser. There is no backend application logic, database, or
authentication.

## Actors

- **Single user** — opens the site in a web browser and views the game
  library. No login is required.

## Systems and components

```
Browser
  └── washabi web app (static files)
        ├── index.html        page shell and semantic structure
        ├── styles.css        responsive dark terminal-inspired gamer theme
        ├── app.js            fetches data, renders game cards, fuzzy search, error state
        ├── assets/logo.svg   stylized wasabi root logo
        └── data/games.json   game library data
Static file server (e.g. python3 -m http.server)
  └── serves the repository root over HTTP
```

### Frontend

- **Technology:** HTML5, CSS3, vanilla JavaScript (native ES modules).
- **Rendering:** `app.js` fetches `data/games.json` on load and renders one
  card per game into a responsive CSS grid. A loading/error status message is
  shown if fetching fails.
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

### Data

- **Storage:** a single static JSON file, `data/games.json`, containing a
  `games` array. Fields per game: `id`, `title`, `genre`, `year`,
  `description`.
- **Current contents:** Doom, Dune 2, Goblins 3.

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

## Testing

- `tests/test_app.py` uses Python's standard-library `unittest` and
  `http.server` to start a temporary server and verify that the required games
  are present with complete fields and that the page and static assets are
  served without authentication.

## Relationships to decisions

- [0001 — Static web app without a framework](decisions/0001-static-web-app-without-framework.md)
- [0002 — JSON file as game data source](decisions/0002-json-file-as-data-source.md)
- [0003 — No authentication for a single user](decisions/0003-no-authentication.md)
- [0004 — Client-side fuzzy title search](decisions/0004-client-side-fuzzy-title-search.md)
- [0005 — Retro terminal design and gamer-oriented language](decisions/0005-retro-terminal-design-for-nerdy-gamers.md)
- [0006 — Dependabot for dependency updates](decisions/0006-dependabot-for-dependency-updates.md)
