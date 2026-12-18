# Setup

## Local development

Run the washabi server with Python's standard library:

```sh
WASHABI_SYNC_TOKEN=change-me python3 scripts/server.py
```

Then open <http://localhost:8000>. The repository contains no game data, so
the page shows the marked example games until you synchronize a Playnite
export or library. The sync endpoint is enabled when `WASHABI_SYNC_TOKEN` is
set; without it the page is still served, but `POST /api/sync` returns HTTP
503. Useful server options: `--host`, `--port`, `--data-dir`, and `--site-root`
(defaults: `127.0.0.1`, `8000`, `<repo>/data`, and the repository root).

## Tests

```sh
python3 -m unittest discover -s tests
```

## Playnite synchronization

The `playnite/` folder is a C# `GenericPlugin` project (targeting .NET
Framework 4.6.2 with `PlayniteSDK`). To install or update it:

1. Download `washabi-playnite-plugin-<version>.zip` from the latest
   [GitHub release](https://github.com/Zeemee7/washabi/releases) (the
   extension version corresponds to the TrunkVer release version), or build it
   locally with the .NET SDK:

   ```sh
   dotnet build playnite/Washabi.Playnite.csproj --configuration Release
   ```

2. Extract the release zip, or copy the contents of
   `playnite/bin/Release/net462/` (`extension.yaml`, `Washabi.Playnite.dll`,
   and `Playnite.SDK.dll`), into Playnite's extensions directory:
   - Portable Playnite: `<Playnite folder>/Extensions/washabi-exporter/`
   - Installed Playnite: `%AppData%\Playnite\Extensions\washabi-exporter/`

3. Create `config.json` in the plugin's user data directory — for installed
   Playnite `%AppData%\Playnite\ExtensionsData\a6084ec8-32aa-44ea-b226-634e2058a5b6\config.json`
   (portable: the Playnite data folder's `ExtensionsData\a6084ec8-32aa-44ea-b226-634e2058a5b6\`)
   — with the washabi server URL and the shared sync token (see
   `playnite/config.example.json`):

   ```json
   {
     "serverUrl": "https://games.simon-erhardt.de",
     "syncToken": "replace_me"
   }
   ```

   Use `http://localhost:8000` as `serverUrl` to sync to a locally running
   server, or `https://games.simon-erhardt.de` for the deployed one. The
   `syncToken` must match the server's `WASHABI_SYNC_TOKEN`. If `serverUrl` is
   omitted it defaults to `https://games.simon-erhardt.de`; `url` and `token`
   are accepted as aliases. A `config.json` next to the plugin DLL is also
   accepted as a legacy fallback; the user data directory is preferred because
   Playnite replaces extension folders on updates.
4. Restart Playnite. On every `OnLibraryUpdated` event (after libraries and
   metadata providers finish updating), the plugin builds a zip of
   `playnite-export.json` and `thumbnails/` in the background and posts it to
   `<serverUrl>/api/sync` with `Authorization: Bearer <syncToken>`. The server
   validates and maps the export with `scripts/sync_playnite.py`, atomically
   replaces `games.json` and `thumbnails/` in its data directory, and returns
   the added/updated/removed counts. No user interaction is required. Failures
   are logged to `sync.log` in the plugin's user data directory.

The Extensions menu also offers **Sync library to washabi** (manual push) and
**Export library for washabi** (writes a JSON file plus `thumbnails/` for the
offline CLI).

### HTTP sync API

The server exposes:

- `GET /api/health` — returns `{"status": "ok"}`.
- `POST /api/sync` — authenticated with `Authorization: Bearer
  <WASHABI_SYNC_TOKEN>`. Accepts:
  - `application/zip`: archive containing `playnite-export.json` and optional
    `thumbnails/<file>` entries (used by the Playnite plugin),
  - `multipart/form-data`: an `export` part with the JSON export plus optional
    thumbnail file parts,
  - `application/json`: a Playnite export (`{"games": [...]}` or a bare array)
    without local thumbnail files.

  On success returns JSON with `added`, `updated`, `removed`, and `total`.
  Invalid input returns HTTP 400 and leaves the existing library untouched;
  missing/wrong tokens return 401.

Library viewing (`/`, `/data/games.json`, thumbnails) needs no authentication.

### Offline CLI sync

`scripts/sync_playnite.py` remains usable standalone with any Playnite JSON
export (containing a `games` array, or a bare array, with Playnite-style fields
such as `Name`, `Description`, `Genres`, `ReleaseDate`, and
`Thumbnail`/`CoverImage`):

```sh
python3 scripts/sync_playnite.py path/to/playnite-export.json
```

It replaces `data/games.json` and `data/thumbnails/` with the games from
Playnite, maps title/description/genre/year/thumbnail, reports added, updated,
and removed games, and removes stale thumbnails. Local covers referenced by
the export are copied; missing or unsupported thumbnails use
`assets/thumbnail-placeholder.svg`. Use `--output` for a different JSON path.
Invalid exports are rejected without touching the existing library.

## Releasing

From a checkout with push access to the repository, run:

```sh
scripts/release.sh
```

The script fetches the latest commit on `main`, creates a
[TrunkVer](https://trunkver.org) tag
`<UTC timestamp>.0.0-g<short-sha>-local`, and pushes it. The tag push triggers
`.github/workflows/release.yml`, which validates the tag and that its commit is
on `main`, runs the tests, stamps the Playnite plugin manifest version, builds
and packages the plugin, tags the commit's Docker image with the release
version, and creates a GitHub release with generated notes and the plugin zip
attached. Only create releases whose commit has already been published
successfully by the `Publish` workflow (the release workflow waits for the
commit image to appear).

## Deployment

The project ships a `Dockerfile` based on `python:3.13-alpine` that runs
`scripts/server.py` on port 80 as a non-root user. On every push to `main`
(and via manual dispatch), `.github/workflows/publish.yml` runs the tests and
publishes the image to GitHub Container Registry as
`ghcr.io/zeemee7/washabi` with the tags `latest` and the commit SHA. The
release workflow in `.github/workflows/release.yml` tags that commit image with
the TrunkVer release version (see the Releasing section).

The server stores the synchronized library in `/app/data`, declared as a
volume. Mount persistent storage there so the game library survives container
replacements, and set `WASHABI_SYNC_TOKEN` to a secret shared with the
Playnite plugin. For local testing:

```sh
docker build -t washabi .
docker run --rm -p 8080:80 \
  -e WASHABI_SYNC_TOKEN=change-me \
  -v washabi-data:/app/data \
  washabi
```

Integration into and deployment to the `simon-erhardt.de` server (serving the
image at `games.simon-erhardt.de`, including DNS, TLS, Traefik routing, volume
mount, and sync token configuration) are not part of this project.
