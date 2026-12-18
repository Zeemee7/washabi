# Setup

## Local development

Run the washabi server with Python's standard library:

```sh
WASHABI_SYNC_TOKEN=change-me python3 scripts/server.py
```

Then open <http://localhost:8000>. The repository contains no game data, so
the page shows the marked example games until you synchronize a Playnite
export or library. The sync API is enabled when `WASHABI_SYNC_TOKEN` is set;
without it the page is still served, but the `/api/sync/*` endpoints return
HTTP 503. Useful server options: `--host`, `--port`, `--data-dir`, and
`--site-root` (defaults: `127.0.0.1`, `8000`, `<repo>/data`, and the repository
root).

## Tests

```sh
python3 -m unittest discover -s tests
```

## Playnite synchronization

The `playnite/` folder is a C# `GenericPlugin` project (targeting .NET
Framework 4.6.2 with `PlayniteSDK`). To install or update it:

1. Download `washabi-playnite-plugin-<version>.zip` from the latest
   [GitHub release](https://github.com/Zeemee7/washabi/releases) (the
   extension version corresponds to the release version), or build it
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
   metadata providers finish updating), the plugin fetches the current library
   identities, uploads only missing games in batches of 25 as zips of
   `playnite-export.json` and `thumbnails/` to `<serverUrl>/api/sync/games`
   with `Authorization: Bearer <syncToken>`, and finally reconciles removals
   via `<serverUrl>/api/sync/reconcile`. Each accepted batch is persisted
   immediately by `scripts/sync_playnite.py`, so a cancelled sync does not
   require already transferred games to be sent again later. Existing games
   are left untouched. No user interaction is required. Failures are logged to
   `sync.log` in the plugin's user data directory.

The Extensions menu also offers **Sync library to washabi** (manual push) and
**Export library for washabi** (writes a JSON file plus `thumbnails/` for the
offline CLI).

### HTTP sync API

The server exposes:

- `GET /api/health` — returns `{"status": "ok"}`.

All sync endpoints below are authenticated with `Authorization: Bearer
<WASHABI_SYNC_TOKEN>`; missing/wrong tokens return 401 and an unconfigured
server token returns 503.

- `GET /api/sync/library` — returns the current library identities
  `{"games": [{"id", "title", "playniteId"}]}`.
- `POST /api/sync/games` — incrementally adds missing games. Accepts:
  - `application/zip`: archive containing `playnite-export.json` and optional
    `thumbnails/<file>` entries (used by the Playnite plugin),
  - `multipart/form-data`: an `export` part with the JSON export plus optional
    thumbnail file parts,
  - `application/json`: a Playnite export (`{"games": [...]}` or a bare array)
    without local thumbnail files.

  Only games not already present are added; existing games are left untouched.
  Each batch is persisted atomically and returns JSON with `added`, `skipped`,
  and `total`. Invalid input returns HTTP 400 and leaves the existing library
  untouched.
- `POST /api/sync/reconcile` — accepts `application/json` with a Playnite export
  whose games identify the complete current Playnite library (Playnite `Id`
  and `Name` suffice). Removes washabi games absent from that list, prunes
  unused thumbnails, and returns JSON with `removed` and `total`.

Library viewing (`/`, `/data/games.json`, thumbnails) needs no authentication.

### Offline CLI sync

`scripts/sync_playnite.py` remains usable standalone with any Playnite JSON
export (containing a `games` array, or a bare array, with Playnite-style fields
such as `Name`, `Description`, `Genres`, `ReleaseDate`, and
`Thumbnail`/`CoverImage`):

```sh
python3 scripts/sync_playnite.py path/to/playnite-export.json
```

It incrementally updates `data/games.json` and `data/thumbnails/`: games
missing from washabi are added (mapped title/description/genre/year/thumbnail
plus the optional Playnite GUID), existing games are left untouched, games
missing from Playnite are removed, and stale thumbnails are pruned. It reports
added, skipped, and removed games. Local covers referenced by the new games
are copied; missing or unsupported thumbnails use
`assets/thumbnail-placeholder.svg`. Use `--output` for a different JSON path.
Invalid exports are rejected without touching the existing library.

## Releasing

From a checkout with push access to the repository, run:

```sh
scripts/release.sh
```

The script fetches the latest commit on `main`, creates a release version
based on [TrunkVer](https://trunkver.org) without the source and build
references (`<UTC timestamp>.0.0`, for example `20261218230055.0.0`), and
pushes a tag with that version. The tag push triggers
`.github/workflows/release.yml`, which validates the release version and that
its commit is on `main`, runs the tests, stamps the Playnite plugin manifest
version (the four-part `.NET` version derived from the timestamp with a `.0`
revision), builds and packages the plugin, tags the commit's Docker image with
the release version, and creates a GitHub release with generated notes and the
plugin zip attached. Only create releases whose commit has already been published
successfully by the `Publish` workflow (the release workflow waits for the
commit image to appear).

## Deployment

The project ships a `Dockerfile` based on `python:3.13-alpine` that runs
`scripts/server.py` on port 80 as a non-root user. On every push to `main`
(and via manual dispatch), `.github/workflows/publish.yml` runs the tests and
publishes the image to GitHub Container Registry as
`ghcr.io/zeemee7/washabi` with the tags `latest` and the commit SHA. The
release workflow in `.github/workflows/release.yml` tags that commit image with
the release version (see the Releasing section).

The server stores the synchronized library incrementally in `/app/data`,
declared as a volume. Mount persistent storage there so the game library and
per-batch sync progress survive container replacements, and set
`WASHABI_SYNC_TOKEN` to a secret shared with the Playnite plugin. For local testing:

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
