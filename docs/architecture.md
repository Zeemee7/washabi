# Architecture

## Overview

washabi is a small web application that presents one user's game library in the
browser and accepts library updates from Playnite over HTTP. The repository
contains no game list or metadata: the library data and thumbnail images
(`data/games.json`, `data/thumbnails/`) are stored at runtime in a persistent
data directory (`/app/data` in Docker) and are not committed. A single Python
standard-library HTTP server (`scripts/server.py`) serves the static frontend,
exposes an authenticated sync API, and persists uploaded libraries. The site is
packaged as a Docker image and published to GitHub Container Registry (GHCR);
integration into and deployment to `simon-erhardt.de` (serving it at
<https://games.simon-erhardt.de>) are outside this project and are responsible
for mounting the persistent data volume and setting the sync token. When no
data is available, the frontend shows three marked example games.

## Actors

- **Single user (viewer)** — opens `https://games.simon-erhardt.de` in a web
  browser from any device. No login is required.
- **Single user (Playnite on Windows)** — opens Playnite; its schedule/library
  update fetches library games and metadata, then the washabi Playnite plugin
  automatically sends the library over HTTP to the configured washabi server
  (for example a local instance or `https://games.simon-erhardt.de`).
- **Playnite** — desktop game library manager and authoritative source of game
  metadata (name, description, genres, release date, cover art).
- **Single user (developer machine)** — runs `scripts/server.py` locally,
  `scripts/sync_playnite.py` manually if needed, and `scripts/release.sh` to
  create and push a TrunkVer release tag.
- **GitHub / GitHub Actions** — repository host, CI (tests), Docker image
  publisher, and release publisher (GitHub Releases with the versioned Playnite
  plugin; tag-triggered release workflow).
- **GitHub Container Registry (GHCR)** — stores the published washabi Docker
  images (`ghcr.io/zeemee7/washabi`), tagged with the commit SHA and `latest`
  by the main workflow and with the TrunkVer release version by the release
  workflow.
- **External `simon-erhardt.de` integration** — consumes the published Docker
  image, configures `WASHABI_SYNC_TOKEN`, mounts the `/app/data` volume, and
  serves it at `games.simon-erhardt.de`; owned outside this repository.

## Systems and components

```
Playnite (Windows desktop)
  └── playnite/ C# GenericPlugin (Washabi.Playnite.dll + extension.yaml)
        ├── overrides OnLibraryUpdated (after Playnite library/metadata update)
        ├── builds export bundle: playnite-export.json + copied covers
        └── posts a zip of the bundle over HTTP to <serverUrl>/api/sync
              (Authorization: Bearer <syncToken>; serverUrl configured locally)
              │
              ▼
washabi server (scripts/server.py, Python standard library)
  ├── ThreadingHTTPServer on port 80 (Docker) or 8000 (local default)
  ├── static frontend: index.html, styles.css, app.js, assets/, data/
  ├── GET /api/health
  ├── POST /api/sync (Bearer token from WASHABI_SYNC_TOKEN)
  │     ├── accepts application/json, multipart/form-data, or application/zip
  │     ├── runs scripts/sync_playnite.py validation + metadata mapping
  │     └── atomically writes <data-dir>/games.json + <data-dir>/thumbnails/
  └── persistent /app/data volume (external deployment mounts storage)
              │
              ▼
GitHub repository (washabi) + GitHub Actions
  ├── .github/workflows/publish.yml (push to main / manual dispatch):
  │     ├── runs Python unittest suite
  │     └── builds Dockerfile and publishes image to GHCR
  │           ghcr.io/zeemee7/washabi:{latest,<commit-sha>}
  ├── .github/workflows/release.yml (pushed TrunkVer tag from release.sh):
  │     ├── validates TrunkVer tag and that its commit is on main
  │     ├── runs tests, stamps numeric Playnite version into extension.yaml
  │     ├── builds plugin and attaches washabi-playnite-plugin-<tag>.zip
  │     ├── retags commit-SHA image to ghcr.io/zeemee7/washabi:<trunkver>
  │     └── creates GitHub release with generated notes and plugin zip
  └── Dockerfile
        └── python:3.13-alpine running scripts/server.py as non-root user
              │
              ▼
GitHub Container Registry (ghcr.io)
  └── published images: latest, commit SHA, TrunkVer release tags
              │
              ▼
External simon-erhardt.de deployment (outside this project)
  └── pulls image, mounts /app/data, sets WASHABI_SYNC_TOKEN, routes
      https://games.simon-erhardt.de (DNS/TLS/Traefik)

Browser
  └── static site (index.html, styles.css, app.js, assets/)
        ├── fetches data/games.json (404 or empty library -> marked example games)
        ├── renders game cards with lazy-loaded thumbnails from data/thumbnails/
        ├── fuzzy title search, live count, example/empty/error states
        └── relative image paths resolved against data/games.json URL
```

### Frontend

- **Technology:** HTML5, CSS3, vanilla JavaScript (native ES modules, no build
  step, no runtime dependencies).
- **Rendering:** `app.js` fetches `data/games.json` on load and renders cards
  into a responsive CSS grid in incremental batches of 60, triggered as an
  `IntersectionObserver` sentinel approaches the viewport (with a fallback to
  render all batches when unsupported). Offscreen cards use
  `content-visibility: auto`. This keeps up to 5000 games smooth. Each card
  shows a 3:4 poster thumbnail (`loading="lazy"`, `decoding="async"`, empty
  `alt` because the title follows in the same card), title, optional
  genre/year, and description. Thumbnail paths are resolved relative to the
  `games.json` URL; missing images or load errors fall back to
  `assets/thumbnail-placeholder.svg`. A status message reports loading and
  fetch errors.
- **Search:** a labeled search input filters the in-memory game list by title
  using case-insensitive subsequence (fuzzy) matching, with rendering
  debounced by 100ms. The count shows the number of visible games, and an
  empty-state message appears when no titles match.
- **Accessibility:** semantic landmarks (`header`, `main`, `footer`), `h1`–`h3`
  heading hierarchy, live status/count announcements, native focus support,
  meaningful image fallbacks, and `prefers-reduced-motion` handling.
- **Design:** refined dark editorial theme aimed at mature gamers with large
  libraries — restrained wasabi-green accents on a dark neutral background,
  system sans-serif typography, subtle card surfaces and hover states, a
  slightly denser responsive grid, stylized wasabi root SVG logo, card cover
  art, and neutral professional copy.

### Playnite synchronization

- **Playnite plugin:** `playnite/` is a C# `GenericPlugin` targeting .NET
  Framework 4.6.2 (`Washabi.Playnite.csproj`, `PlayniteSDK` 6.20.0,
  `extension.yaml` with `Type: GenericPlugin` and `Module:
  Washabi.Playnite.dll`). It adds two Extensions menu items ("Sync library to
  washabi", "Export library for washabi") and overrides `OnLibraryUpdated`,
  which Playnite calls automatically after all library plugins finish updating
  and fetching metadata.
- **Automatic flow:** `OnLibraryUpdated` runs the sync in the background. The
  plugin builds an export bundle in a temp directory: `playnite-export.json`
  with raw records (`Name`, `Description`, `Genres`, `ReleaseDate`,
  `Thumbnail`) and `thumbnails/<PlayniteId>.<ext>` copied from Playnite's
  `CoverImage` database files (remote `http(s)` / `data:image/` cover URLs are
  passed through). It zips the bundle and sends it as `POST
  <serverUrl>/api/sync` with `Content-Type: application/zip` and an
  `Authorization: Bearer <syncToken>` header. Configuration (`serverUrl`,
  default `https://games.simon-erhardt.de`; `syncToken`, also accepts
  `token` as an alias) is read from `config.json` in the plugin's user data
  directory (`GetPluginUserDataPath()`), with a fallback next to the plugin
  DLL. Failures are logged to `sync.log` in the plugin user data directory and
  via Playnite's logger, and never block Playnite with dialogs. There is no
  GitHub credential or GitHub API dependency in the plugin.
- **HTTP server:** `scripts/server.py` serves the frontend from the repository
  root (frontend files, `assets/`, and the data directory only; no directory
  listings) and exposes `GET /api/health` and `POST /api/sync`. The sync
  endpoint requires the `WASHABI_SYNC_TOKEN` environment variable and a
  matching Bearer token; if no token is configured the endpoint returns 503.
  It accepts Playnite exports as `application/json`,
  `multipart/form-data` (`export` JSON part plus thumbnail files), or
  `application/zip` containing `playnite-export.json` and optional
  `thumbnails/`. Archive paths are restricted to those two entries and
  thumbnail suffixes are validated. Sync responses return JSON with `added`,
  `updated`, `removed`, and `total`. Uploads are bounded by a configurable
  maximum size (`max_upload_bytes`, default 2 GiB), and syncs are serialized
  with a lock.
- **Sync CLI:** `scripts/sync_playnite.py` (Python standard library only) is
  shared by the server and remains usable manually with any Playnite JSON
  export: `python3 scripts/sync_playnite.py playnite.json`. It accepts
  `{ "games": [...] }` or a bare array with case-insensitive field names.
- **Sync semantics:** the Playnite dataset is authoritative and the sync is a
  full replacement of `data/games.json` and `data/thumbnails/`. Games only in
  Playnite are added, games only in the old washabi file are removed, and
  metadata of retained games is updated. The CLI reports added/updated/removed
  titles; the HTTP API returns the same lists.
- **Metadata mapping:** title from `Name`; `id` from a lowercase ASCII slug of
  the title (numeric suffixes for duplicates); description from HTML
  `Description` stripped to plain text; thumbnail from `Thumbnail` (or
  `CoverImage`) — local files relative to the export are copied to
  `thumbnails/<id>.<ext>`, remote URLs are kept, missing/unsupported values
  become `../assets/thumbnail-placeholder.svg`; `genre` from Playnite genres
  joined with `", "`; `year` from `ReleaseDate`/`ReleaseYear`. Missing optional
  metadata becomes `""` or `null`. Games are sorted case-insensitively by
  title.
- **Safety:** input is validated before writing. Malformed input or a game
  without a title causes a 400 response (or non-zero CLI exit) and leaves the
  existing library and thumbnails untouched. JSON and the entire `thumbnails/`
  directory are staged in temp paths, swapped via atomic renames, and restored
  on failure so the served files are never partially written; unused
  thumbnail files are pruned.

### Data

- **Storage:** generated, git-ignored `data/games.json` containing a `games`
  array plus `data/thumbnails/` images (only `data/.gitkeep` is tracked). In
  Docker these live under `/app/data`, declared as a volume so the external
  deployment can persist them. Fields per game: `id`, `title`, `genre`,
  `year`, `description`, `thumbnail`. `thumbnail` is a path relative to
  `games.json` (`thumbnails/<id>.<ext>` or
  `../assets/thumbnail-placeholder.svg`) or an absolute `http(s)`/`data:image/`
  URL. Genre and description may be empty, year may be null, and thumbnail
  always has a usable fallback.
- **Repository contents:** no game list or metadata; empty libraries render
  the example games defined in the frontend.
- **Source of truth:** the user's Playnite library, applied automatically over
  HTTP by the extension, or manually by `scripts/sync_playnite.py`.

### Hosting and repository automation

- **Public URL:** <https://games.simon-erhardt.de>. The integration into and
  deployment to `simon-erhardt.de` (including DNS, TLS, reverse proxy, data
  volume, and sync token) are outside this project; it consumes the published
  image.
- **Container image:** `Dockerfile` builds a `python:3.13-alpine` image that
  runs `scripts/server.py` as a non-root user on port 80. It copies
  `index.html`, `styles.css`, `app.js`, `assets/`, `scripts/server.py`, and
  `scripts/sync_playnite.py`; it creates and owns `/app/data`, declares it as
  a `VOLUME`, and sets `WASHABI_DATA_DIR=/app/data`. `.dockerignore` keeps
  unrelated repository files out of the build context.
- **Continuous integration:** `.github/workflows/publish.yml` runs on every
  push to `main` and via `workflow_dispatch`: runs the test suite, then builds
  the image and pushes it to GitHub Container Registry as
  `ghcr.io/zeemee7/washabi` tagged `latest` and with the commit SHA. It uses
  the workflow `GITHUB_TOKEN` with `packages: write` (no `contents: write`).
- **Releases:** `scripts/release.sh` fetches the latest commit on `main`,
  creates a [TrunkVer](https://trunkver.org) tag
  `<UTC timestamp>.0.0-g<short-sha>-local`, and pushes it.
  `.github/workflows/release.yml` triggers on those tags, validates the tag and
  that the tagged commit is on `main`, runs tests, derives a valid .NET
  extension version (`YYYY.MM.DD.HHMMSS`) from the tag timestamp, stamps and
  builds the Playnite plugin, packages it with `extension.yaml`,
  `Washabi.Playnite.dll`, and `Playnite.SDK.dll`, retags the commit-SHA Docker
  image with the release version, and creates a GitHub release with the plugin
  zip attached via `gh release create`. Both workflows use the workflow
  `GITHUB_TOKEN`; no deployment secrets are stored in the repository.
- **Local development:** run `WASHABI_SYNC_TOKEN=<token> python3
  scripts/server.py` (serves <http://localhost:8000> with the sync endpoint
  enabled; omit the variable to view only). The container can be built and run
  locally with `docker build -t washabi .` and `docker run --rm -p 8080:80 -e
  WASHABI_SYNC_TOKEN=<token> -v washabi-data:/app/data washabi`. The Playnite
  plugin builds with `dotnet build playnite/Washabi.Playnite.csproj
  --configuration Release`.
- **Dependabot:** `.github/dependabot.yml` covers `github-actions`, `pip`,
  `nuget` (`/playnite`), and `docker` weekly, each with a 4-day cool-down
  (`cooldown.default-days: 4`). No third-party runtime dependencies exist for
  the frontend or server.

## Security

- Exactly one user; no authentication is implemented for viewing because the
  library is read-only and non-sensitive, and is intentionally publicly
  readable over the internet.
- The sync endpoint is write access and requires `Authorization: Bearer
  <WASHABI_SYNC_TOKEN>` with a constant-time comparison; when the environment
  variable is unset, sync is disabled (503). The token is stored only in the
  local Playnite plugin `config.json` (plugin user data directory, or legacy
  location next to the plugin DLL) and in the deployment's environment, over
  HTTPS on the public host.
- The image publishing workflow uses the ephemeral `GITHUB_TOKEN` with
  `packages: write`; no long-lived deploy key or server credential is stored
  in the repository. Access control for pulling the published image is
  configurable on the GHCR package.
- The server only serves allowed frontend paths, rejects dotfiles,
  directory listings, path traversal, unexpected archive entries, and
  unsupported thumbnail suffixes; input is validated, untrusted HTML
  descriptions are converted to plain text for `textContent` rendering, and
  writes are atomic under a lock.
- Thumbnails from Playnite are served as static images with the placeholder
  fallback; remote URLs are passed through as-is and loaded by the browser.

## Testing

- `tests/test_app.py` starts a temporary static server and verifies page and
  static assets without authentication, the example-game frontend setup, that
  library data is git-ignored/untracked, and (when a generated library is
  present) the library schema and served local thumbnails.
- `tests/test_server.py` starts `scripts/server.py` against a temporary data
  directory and verifies static serving and path restrictions, `/api/health`,
  auth failure/disabled states, JSON/multipart/zip syncs, thumbnail storage
  and stale cleanup, atomic rejection of invalid input, and archive traversal
  rejection.
- `tests/test_sync_playnite.py` verifies Playnite sync behavior: add/update/
  remove, metadata normalization, thumbnail copying, remote thumbnails and
  placeholder fallback, stale thumbnail cleanup, duplicate slugs, atomic
  failure on invalid input, and the CLI report.
- `tests/test_plugin.py` verifies the Playnite manifest declares a
  `GenericPlugin` DLL with a valid .NET version, no PowerShell script extension
  remains, the C# project references `PlayniteSDK`, `OnLibraryUpdated`, and
  compression support, the plugin uploads a zip over HTTP, the example config
  has `serverUrl` and `syncToken`, the Dockerfile runs the server with a data
  volume, and the publish/release workflows publish the commit-SHA image,
  tag-triggered release, plugin zip, release version image tag, and GitHub
  release.
- `tests/test_release.py` verifies TrunkVer validation, numeric Playnite version
  mapping, manifest stamping, and that `scripts/release.sh` pushes a valid
  TrunkVer tag on the remote `main` HEAD.

## Relationships to decisions

- [0001 — Static web app without a framework](decisions/0001-static-web-app-without-framework.md)
- [0002 — JSON file as game data source](decisions/0002-json-file-as-data-source.md)
- [0003 — No authentication for a single user](decisions/0003-no-authentication.md)
- [0004 — Client-side fuzzy title search](decisions/0004-client-side-fuzzy-title-search.md)
- [0005 — Retro terminal design and gamer-oriented language (obsolete)](decisions/obsolete/0005-retro-terminal-design-for-nerdy-gamers.md)
- [0006 — Dependabot for dependency updates](decisions/0006-dependabot-for-dependency-updates.md)
- [0007 — Playnite sync via offline JSON export (obsolete)](decisions/obsolete/0007-playnite-sync-via-offline-json-export.md)
- [0008 — Playnite metadata mapping and full-replacement sync](decisions/0008-playnite-metadata-mapping.md)
- [0009 — Thumbnails as static files with placeholder fallback](decisions/0009-thumbnails-as-static-files.md)
- [0010 — Automatic Playnite sync via GitHub commits (obsolete)](decisions/obsolete/0010-automatic-playnite-sync-via-github.md)
- [0011 — Hosting on games.simon-erhardt.de behind existing Traefik (obsolete)](decisions/obsolete/0011-hosting-on-games-subdomain-behind-traefik.md)
- [0012 — Publish a Docker image to GitHub Container Registry](decisions/0012-publish-docker-image-to-github.md)
- [0013 — Playnite integration as a C# generic plugin](decisions/0013-playnite-csharp-generic-plugin.md)
- [0014 — Incremental game card rendering for large libraries](decisions/0014-incremental-game-card-rendering.md)
- [0015 — Refined dark design for mature gamers](decisions/0015-refined-dark-design-for-mature-gamers.md)
- [0016 — Example games for an empty library](decisions/0016-example-games-for-empty-library.md)
- [0017 — Keep game data out of the repository](decisions/0017-keep-game-data-out-of-repository.md)
- [0018 — Provide the Playnite plugin as a GitHub Actions artifact (obsolete)](decisions/obsolete/0018-playnite-plugin-as-github-artifact.md)
- [0019 — TrunkVer release tags and automated GitHub releases](decisions/0019-trunkver-release-tags-and-automated-github-releases.md)
- [0020 — Map the TrunkVer release tag to a numeric Playnite plugin version](decisions/0020-playnite-plugin-version-mapping.md)
- [0021 — Tag the release Docker image from the commit-SHA image build](decisions/0021-docker-release-image-retagged-from-main-build.md)
- [0022 — HTTP sync endpoint in the washabi server](decisions/0022-http-sync-endpoint-in-washabi-server.md)
- [0023 — Python standard-library HTTP server replacing nginx](decisions/0023-python-stdlib-http-server.md)
