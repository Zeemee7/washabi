# washabi

**washabi** — from the South German “Was habe ich?” (“What do I have?”) — is a
small web application for viewing a personal game library in the browser,
designed for nerdy gamers with a dark retro-terminal look and playful copy.
It currently lists **Doom**, **Dune 2**, and **Goblins 3**, and supports fuzzy
title search to filter the library as you type.

The project has no authentication: it is built for a single user.

## Running locally

No build step or dependencies are required. Serve the repository root with any
static web server, for example Python's built-in server:

```sh
python3 -m http.server 8000
```

Then open <http://localhost:8000>.

## Tests

```sh
python3 -m unittest discover -s tests
```

## Documentation

- [Architecture](docs/architecture.md)
- Hosted on GitHub; dependencies are kept up-to-date by Dependabot
  (`.github/dependabot.yml`).
- [Decisions](docs/decisions/)
  - [Static web app without a framework](docs/decisions/0001-static-web-app-without-framework.md)
  - [JSON file as game data source](docs/decisions/0002-json-file-as-data-source.md)
  - [No authentication for a single user](docs/decisions/0003-no-authentication.md)
  - [Client-side fuzzy title search](docs/decisions/0004-client-side-fuzzy-title-search.md)
  - [Retro terminal design and gamer-oriented language](docs/decisions/0005-retro-terminal-design-for-nerdy-gamers.md)
  - [Dependabot for dependency updates](docs/decisions/0006-dependabot-for-dependency-updates.md)
- [Requirements](requirements.md)
