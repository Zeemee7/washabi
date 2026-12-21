# Setup

## Local development

Run the Washabi server with Python's standard library:

```sh
WASHABI_SYNC_TOKEN=change-me python3 scripts/server.py
```

Then open <http://localhost:8000>. The repository contains no game data, so
the page shows the marked example games until you synchronize a Playnite
export or library. The sync API is enabled when `WASHABI_SYNC_TOKEN` is set;
without it the page is still served, but the `/api/sync/*` endpoints return
HTTP 503. A subtle fixed badge in the bottom-right corner shows the version
reported by `GET /api/version`, visible without scrolling; set
`WASHABI_VERSION` to override the local `dev` default. Useful server options:
`--host`, `--port`, `--data-dir`, and `--site-root` (defaults: `127.0.0.1`,
`8000`, `<repo>/data`, and the repository root).

## Tests

```sh
python3 -m unittest discover -s tests
```

## Playnite synchronization

The user's Playnite library is the source of truth. Install the
[DuplicateHider](https://github.com/felixkmh/DuplicateHider) extension in
Playnite (and enable automatic duplicate hiding) so duplicate copies of a game
are hidden and grouped; Washabi Sync merges their source libraries into one
canonical game. Hidden games are removed from Washabi, and only new,
incomplete, or changed games are transferred.

The `playnite/` folder is a C# `GenericPlugin` project (targeting .NET
Framework 4.6.2 with `PlayniteSDK`). To install or update the latest release
on the dev machine, run:

```sh
scripts/install_plugin.py
```

The script uses the authenticated GitHub CLI (`gh`) to fetch
`washabi-playnite-plugin-<version>.zip` from the latest
[GitHub release](https://github.com/Zeemee7/washabi/releases) (the extension
version corresponds to the release version), extracts it, and replaces all
files in
`/mnt/c/Users/simon/AppData/Roaming/Playnite/Extensions/washabi-playnite-plugin`.
Run `gh auth login` first if `gh` is not authenticated. Close Playnite before
running the script because it locks the installed plugin DLL. Use `--target
<directory>` to install into a different Playnite extensions directory.

Alternatively, follow these manual steps:

1. Download the release zip or build the plugin locally with the .NET SDK:

   ```sh
   dotnet build playnite/Washabi.Playnite.csproj --configuration Release
   ```

2. Extract the release zip, or copy `extension.yaml`, `logo.png`, and
   `Washabi.Playnite.dll` from `playnite/bin/Release/net462/` into Playnite's
   extensions directory (Playnite provides `Playnite.SDK.dll` itself):
   - Portable Playnite: `<Playnite folder>/Extensions/washabi-playnite-plugin/`
   - Installed Playnite: `%AppData%\Playnite\Extensions\washabi-playnite-plugin/`

3. Restart Playnite and open the plugin's settings in Playnite (via the
   extension's settings entry in Playnite's Extensions/Settings UI). Enter the
   Washabi server URL and the shared sync token, and save:
   - **Server URL**: defaults to `https://games.simon-erhardt.de`; use
     `http://localhost:8000` to sync to a locally running server. Must be an
     absolute `http://` or `https://` URL.
   - **Sync token**: must match the server's `WASHABI_SYNC_TOKEN`.

   Existing `config.json` settings with `serverUrl`/`syncToken` in the plugin
   user data directory (`%AppData%\Playnite\ExtensionsData\a6084ec8-32aa-44ea-b226-634e2058a5b6\config.json`,
   or the comparable portable data folder) are loaded automatically; a
   `config.json` next to the plugin DLL is also read once as a legacy fallback
   (with `url` and `token` accepted as aliases), and the settings are then
   persisted through Playnite's plugin settings API.
4. On every `OnLibraryUpdated` event (after libraries and
   metadata providers finish updating), the plugin reads DuplicateHider's
   duplicate groups, builds one canonical visible game per group with merged
   source libraries, computes a versioned metadata hash for each game, and
   fetches the current Washabi library snapshot (including `syncApiVersion`,
   `metadataHash`, and `missingMetadata`) from
   `<serverUrl>/api/sync/library`. It checks that the server's sync API
   version matches the plugin before preparing or uploading anything; if the
   server is incompatible (or too old to advertise a version), sync is
   prevented without writes and an error appears under Playnite's bell icon
   telling you to update the plugin or server. Otherwise it uploads only
   games that are new, incomplete, changed, or missing a Playnite ID in
   batches of 25 as zips of `playnite-export.json` and `thumbnails/` to
   `<serverUrl>/api/sync/games` with `Authorization: Bearer <syncToken>` and
   `X-Washabi-Sync-Api-Version: 1`, and finally reconciles hidden/removed
   games via `<serverUrl>/api/sync/reconcile`. Each accepted batch is persisted
   immediately by `scripts/sync_playnite.py`, so a cancelled sync does not
   require already transferred games to be sent again later. No user
   interaction is required. During sync, progress is shown in Playnite's
   status area as `Synced <done>/<total> games to Washabi`. Actions are logged
   through Playnite's standard plugin log; errors and missing configuration
   appear under Playnite's bell icon, and no dialogs or popups are shown.

The Extensions menu also offers **Sync library to Washabi** (manual push).

### HTTP sync API

The server exposes:

- `GET /api/health` — returns
  `{"status": "ok", "syncApiVersion": 1}`.
- `GET /api/version` — public; returns `{"version": "<release version>"}` from
  `WASHABI_VERSION` (default `dev`).

All sync endpoints below are authenticated with `Authorization: Bearer
<WASHABI_SYNC_TOKEN>`; missing/wrong tokens return 401 and an unconfigured
server token returns 503. The server advertises its sync API version as
`syncApiVersion` and in the `X-Washabi-Sync-Api-Version` response header;
write endpoints require a matching `X-Washabi-Sync-Api-Version: 1` request
header and otherwise return HTTP 426 without modifying the library (see
[decisions/0048](../decisions/0048-sync-api-version-compatibility.md)).

- `GET /api/sync/library` — returns the sync API version and the current
  library entries
  `{"syncApiVersion": 1, "games": [{"id", "title", "playniteId", "metadataHash", "missingMetadata"}]}`.
- `POST /api/sync/games` — incrementally adds missing games and updates
  existing games whose required metadata is missing or whose metadata hash
  changed. Requires the sync API version header. Accepts:
  - `application/zip`: archive containing `playnite-export.json` and optional
    `thumbnails/<file>` entries (used by the Playnite plugin),
  - `multipart/form-data`: an `export` part with the JSON export plus optional
    thumbnail file parts,
  - `application/json`: a Playnite export (`{"games": [...]}` or a bare array)
    without local thumbnail files.

  Game metadata includes title, description, thumbnail, release year, source
  libraries, critic score, date added, store links, completion status, and
  categories (`SourceLibraries`, `CriticScore`, `Added`, `StoreLinks`,
  `CompletionStatus`, `Categories`); see
  [decisions/0042](../decisions/0042-extended-game-metadata-schema.md) and
  [decisions/0044](../decisions/0044-metadata-hash-v2.md).
  Each batch is persisted atomically and returns JSON with `added`, `updated`,
  `skipped`, and `total`. Invalid input returns HTTP 400 and leaves the
  existing library untouched. Games marked `Hidden` are ignored.
- `POST /api/sync/reconcile` — requires the sync API version header and
  accepts `application/json` with a Playnite export whose games identify the
  complete current visible Playnite library (Playnite `Id` and `Name` suffice;
  hidden entries are ignored). Removes Washabi games absent from that list,
  prunes unused thumbnails, and returns JSON with `removed` and `total`.

Library viewing (`/`, `/data/games.json`, thumbnails) needs no authentication.

### Offline CLI sync

`scripts/sync_playnite.py` remains usable standalone with any Playnite JSON
export (containing a `games` array, or a bare array, with Playnite-style fields
such as `Name`, `Description`, `ReleaseDate`, `SourceLibraries`/`Source`,
`CriticScore`, `Added`, `StoreLinks`/`Links`, `CompletionStatus`,
`Categories`, and `Thumbnail`/`CoverImage`):

```sh
python3 scripts/sync_playnite.py path/to/playnite-export.json
```

It incrementally updates `data/games.json` and `data/thumbnails/`: missing
games are added, games whose metadata changed or is incomplete in Washabi are
updated (mapped title/description/release year/source libraries/critic
score/date added/store links/completion status/categories/thumbnail plus the
optional Playnite GUID and metadata hash), games missing or hidden in
Playnite are removed, and stale thumbnails are pruned. It reports added,
updated, and removed games. Local covers referenced by new or changed games
are copied; missing or unsupported thumbnails use
`assets/thumbnail-placeholder.svg`. Use `--output` for a different JSON path.
Invalid exports are rejected without touching the existing library.

## Releasing

From a checkout with push access to the repository, run:

```sh
scripts/release.sh
```

The script pushes local `main` to the remote, creates a release version
from the current UTC date and time in the `Major.Minor.Build.Revision` scheme
(`YYYYMMDD.HHMMSS.0.0`, for example `20261218.230055.0.0` for
2026-12-18 23:00:55 UTC), and adds and pushes a tag on the latest commit on
`main` with that version. The tag push
triggers `.github/workflows/release.yml`, which validates the release version
and that its commit is on `main`, runs the tests, stamps the same version into
the Playnite plugin manifest, builds the plugin with the release version as
its DLL file version and informational version, packages the plugin
(`extension.yaml`, `logo.png`, `Washabi.Playnite.dll`), builds and pushes the
Docker image with `WASHABI_VERSION=<version>` tagged with the release version,
and creates a GitHub release with generated notes and the plugin zip attached.
The release image therefore displays its release version in the fixed
viewport-corner badge.
The `Publish` workflow still publishes `latest` and commit-SHA images on every
push to `main`; those images report `dev`.

## Deployment

The project ships a `Dockerfile` based on `python:3.13-alpine` that runs
`scripts/server.py` on port 80 as a non-root user. On every push to `main`
(and via manual dispatch), `.github/workflows/publish.yml` runs the tests and
publishes the image to GitHub Container Registry as
`ghcr.io/zeemee7/washabi` with the tags `latest` and the commit SHA. The
release workflow in `.github/workflows/release.yml` builds and publishes the
release image tagged with the release version and the same version baked in as
`WASHABI_VERSION` (see the Releasing section). Local builds default to `dev`;
pass `--build-arg WASHABI_VERSION=<version>` to override.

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
