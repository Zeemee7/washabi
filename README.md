# washabi

**washabi** — from the South German “Was habe ich?” (“What do I have?”) — is a
small web application for viewing a personal game library in the browser,
designed for nerdy gamers with a dark retro-terminal look and playful copy.
It lists **Doom**, **Dune 2**, and **Goblins 3**, and supports fuzzy title
search to filter the library as you type.

The library is synchronized from the user's [Playnite](https://github.com/JosefNemec/Playnite)
library: games present in Playnite are added or updated, and games no longer
in Playnite are removed.

The project has no authentication: it is built for a single user.

## Running locally

No build step or dependencies are required. Serve the repository root with any
static web server, for example Python's built-in server:

```sh
python3 -m http.server 8000
```

Then open <http://localhost:8000>.

## Playnite integration

1. Install the included Playnite exporter by copying the `playnite/` folder
   into Playnite's extensions directory:
   - Portable Playnite: `<Playnite folder>/Extensions/washabi-exporter/`
   - Installed Playnite: `%AppData%\Playnite\Extensions\washabi-exporter/`

   Restart Playnite.
2. In Playnite, choose **Extensions → Export library for washabi** and save the
   generated JSON file.
3. Synchronize washabi's library from that export:

   ```sh
   python3 scripts/sync_playnite.py path/to/playnite-library.json
   ```

   This replaces `data/games.json` with the games from Playnite, taking title,
   genres, release year, and description (converted from HTML to plain text)
   from the Playnite dataset. The command reports added, updated, and removed
   games. Use `--output` to write to a different file. Other Playnite JSON
   exporters work too, as long as the file contains a `games` array (or is an
   array of games) with Playnite-style fields such as `Name`, `Description`,
   `Genres`, and `ReleaseDate`.

Invalid exports are rejected without touching the existing library.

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
  - [Playnite sync via offline JSON export](docs/decisions/0007-playnite-sync-via-offline-json-export.md)
  - [Playnite metadata mapping and full-replacement sync](docs/decisions/0008-playnite-metadata-mapping.md)
- [Requirements](requirements.md)
