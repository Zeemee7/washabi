# washabi

**washabi** — from the South German “Was habe ich?” (“What do I have?”) — is a
small static web application for viewing a personal game library in the
browser, designed for nerdy gamers with a dark retro-terminal look and playful
copy. Each game has a title, description, and thumbnail; fuzzy title search
filters the library as you type.

The library is synchronized automatically from the user's
[Playnite](https://github.com/JosefNemec/Playnite) library: when Playnite
starts and finishes updating its libraries and metadata, the extension sends
the current library (including cover thumbnails) to GitHub, where GitHub
Actions runs the sync, commits the updated data, and deploys the site.

The app is publicly available at <https://games.simon-erhardt.de> as part of
the `simon-erhardt.de` server, served by nginx behind the existing Traefik.
There is no authentication: it is built for a single user and read-only data.

## Running locally

No build step or dependencies are required. Serve the repository root with any
static web server, for example Python's built-in server:

```sh
python3 -m http.server 8000
```

Then open <http://localhost:8000>.

## Automatic Playnite synchronization

1. Copy the `playnite/` folder into Playnite's extensions directory:
   - Portable Playnite: `<Playnite folder>/Extensions/washabi-exporter/`
   - Installed Playnite: `%AppData%\Playnite\Extensions\washabi-exporter/`
2. Create `config.json` next to `ExportWashabi.psm1` (see
   `playnite/config.example.json`) with a fine-grained GitHub PAT that has
   `contents: write` access to the washabi repository:

   ```json
   {
     "githubToken": "github_pat_...",
     "repository": "Zeemee7/washabi",
     "branch": "main"
   }
   ```

   `repository` and `branch` are optional and default to the values above.
   `config.json` and `sync.log` are git-ignored.
3. Restart Playnite. On every `OnLibraryUpdated` event (after libraries and
   metadata providers finish updating), the extension commits `import/` to
   GitHub. The `Sync and Deploy` workflow runs `scripts/sync_playnite.py`,
   commits `data/games.json` and `data/thumbnails/`, removes `import/`, runs
   the tests, and deploys the site. No user interaction is required. Failures
   are logged to `sync.log` in the extension folder.

The Extensions menu also offers **Sync library to washabi** (manual push) and
**Export library for washabi** (writes a JSON file plus `thumbnails/` for the
offline CLI).

### Offline CLI sync

`scripts/sync_playnite.py` still works standalone with any Playnite JSON export
(containing a `games` array, or a bare array, with Playnite-style fields such
as `Name`, `Description`, `Genres`, `ReleaseDate`, and `Thumbnail`/`CoverImage`):

```sh
python3 scripts/sync_playnite.py path/to/playnite-export.json
```

It replaces `data/games.json` and `data/thumbnails/` with the games from
Playnite, maps title/description/genre/year/thumbnail, reports added, updated,
and removed games, and removes stale thumbnails. Local covers referenced by
the export are copied; missing or unsupported thumbnails use
`assets/thumbnail-placeholder.svg`. Use `--output` for a different JSON path.
Invalid exports are rejected without touching the existing library.

## Deployment

The site is deployed by `.github/workflows/deploy.yml` on every push to `main`
(and via manual dispatch) to the existing `simon-erhardt.de` server:

- `deploy/docker-compose.yml` runs `nginx:alpine` serving the static files
  bind-mounted from `/opt/simon-erhardt.de/data/washabi/site`, joins the
  existing `apps_default` Docker network, and gets its TLS certificate and
  `games.simon-erhardt.de` route from the server's Traefik.
- Prerequisites: a DNS record for `games.simon-erhardt.de` pointing to the
  server, the `DEPLOY_USER_PRIVATE_KEY` GitHub Actions secret (deploy user with
  Docker access), and optionally `DEPLOY_HOST` (default
  `games.simon-erhardt.de`) and `DEPLOY_USER` (default `github-actions`)
  repository variables. If the server's compose network has a different name,
  adjust `deploy/docker-compose.yml`.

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
  - [Playnite sync via offline JSON export (obsolete)](docs/decisions/obsolete/0007-playnite-sync-via-offline-json-export.md)
  - [Playnite metadata mapping and full-replacement sync](docs/decisions/0008-playnite-metadata-mapping.md)
  - [Thumbnails as static files with placeholder fallback](docs/decisions/0009-thumbnails-as-static-files.md)
  - [Automatic Playnite sync via GitHub commits](docs/decisions/0010-automatic-playnite-sync-via-github.md)
  - [Hosting on games.simon-erhardt.de behind existing Traefik](docs/decisions/0011-hosting-on-games-subdomain-behind-traefik.md)
- [Requirements](requirements.md)
