# washabi

**washabi** — from the South German “Was habe ich?” (“What do I have?”) — is a
small static web application for viewing a personal game library in the
browser, designed for nerdy gamers with a dark retro-terminal look and playful
copy. Each game has a title, description, and thumbnail; fuzzy title search
filters the library as you type.

The library is synchronized automatically from the user's
[Playnite](https://github.com/JosefNemec/Playnite) library: when Playnite
starts and finishes updating its libraries and metadata, a small C# Playnite
plugin sends the current library (including cover thumbnails) to GitHub, where
GitHub Actions runs the sync, commits the updated data, and publishes the
site's Docker image.

The app is publicly available at <https://games.simon-erhardt.de> as part of
the `simon-erhardt.de` server; integrating and deploying it there is handled
outside this repository, which provides the Docker image. There is no
authentication: it is built for a single user and read-only data.

## Running locally

No build step or dependencies are required. Serve the repository root with any
static web server, for example Python's built-in server:

```sh
python3 -m http.server 8000
```

Then open <http://localhost:8000>.

## Playnite synchronization

The `playnite/` folder is a C# `GenericPlugin` project (targeting .NET
Framework 4.6.2 with `PlayniteSDK`). To install or update it:

1. Build it with the .NET SDK:

   ```sh
   dotnet build playnite/Washabi.Playnite.csproj --configuration Release
   ```

2. Copy the contents of `playnite/bin/Release/net462/` (`extension.yaml`,
   `Washabi.Playnite.dll`, and `Playnite.SDK.dll`) into Playnite's extensions
   directory:
   - Portable Playnite: `<Playnite folder>/Extensions/washabi-exporter/`
   - Installed Playnite: `%AppData%\Playnite\Extensions\washabi-exporter/`

3. Create `config.json` in the plugin's user data directory — for installed
   Playnite `%AppData%\Playnite\ExtensionsData\a6084ec8-32aa-44ea-b226-634e2058a5b6\config.json`
   (portable: the Playnite data folder's `ExtensionsData\a6084ec8-32aa-44ea-b226-634e2058a5b6\`)
   — with a fine-grained GitHub PAT that has `contents: write` access to the
   washabi repository (see `playnite/config.example.json`):

   ```json
   {
     "githubToken": "github_pat_...",
     "repository": "Zeemee7/washabi",
     "branch": "main"
   }
   ```

   `repository` and `branch` are optional and default to the values above. A
   `config.json` next to the plugin DLL is also accepted as a legacy fallback;
   the user data directory is preferred because Playnite replaces extension
   folders on updates.
4. Restart Playnite. On every `OnLibraryUpdated` event (after libraries and
   metadata providers finish updating), the plugin commits `import/` to GitHub
   in the background. The `Sync and Publish` workflow builds the plugin, runs
   `scripts/sync_playnite.py`, commits `data/games.json` and
   `data/thumbnails/`, removes `import/`, runs the tests, and publishes the
   Docker image. No user interaction is required. Failures are logged to
   `sync.log` in the plugin's user data directory.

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

The project ships a `Dockerfile` that serves the static site with
`nginx:1.31.8-alpine` on port 80. On every push to `main` (and via manual
dispatch), `.github/workflows/publish.yml` builds the Playnite plugin, syncs a
Playnite import if present, runs the tests, and publishes the image to GitHub
Container Registry as `ghcr.io/zeemee7/washabi` with the tags `latest` and the
commit SHA. It uses the built-in `GITHUB_TOKEN` (`packages: write`); no
deployment secrets are required.

Integration into and deployment to the `simon-erhardt.de` server (serving the
image at `games.simon-erhardt.de`, including DNS, TLS, and Traefik routing) are
not part of this project. For local testing:

```sh
docker build -t washabi .
docker run --rm -p 8080:80 washabi
```

## Tests

```sh
python3 -m unittest discover -s tests
```

## Documentation

- [Architecture](docs/architecture.md)
- Hosted on GitHub; all dependencies (GitHub Actions, pip, NuGet, and Docker)
  are kept up-to-date by Dependabot with a 4-day cool-down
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
  - [Hosting on games.simon-erhardt.de behind existing Traefik (obsolete)](docs/decisions/obsolete/0011-hosting-on-games-subdomain-behind-traefik.md)
  - [Publish a Docker image to GitHub Container Registry](docs/decisions/0012-publish-docker-image-to-github.md)
  - [Playnite integration as a C# generic plugin](docs/decisions/0013-playnite-csharp-generic-plugin.md)
  - [Incremental game card rendering for large libraries](docs/decisions/0014-incremental-game-card-rendering.md)
- [Requirements](requirements.md)
