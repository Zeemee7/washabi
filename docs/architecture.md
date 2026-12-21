# Architecture

## Overview

Washabi is a small web application that presents one user's game library in the
browser and accepts incremental library updates from Playnite over HTTP. The
repository contains no game list or metadata: library data and thumbnail images
(`data/games.json`, `data/thumbnails/`) live at runtime in a persistent data
directory (`/app/data` in Docker) and are not committed. A single Python
standard-library HTTP server (`scripts/server.py`) serves the static frontend,
exposes an authenticated sync API, and persists uploaded games incrementally.
The site is packaged as a Docker image and published to GitHub Container
Registry (GHCR); integration into and deployment to `simon-erhardt.de`
(serving it at <https://games.simon-erhardt.de>) are outside this project and
are responsible for mounting the persistent data volume and setting the sync
token. When no data is available, the frontend shows three marked example
games.

## Actors

- **Single user (viewer)** — opens `https://games.simon-erhardt.de` in a web
  browser from any device. No login is required.
- **Single user (Playnite on Windows)** — opens Playnite; after Playnite has
  updated its libraries and fetched metadata, the Washabi Playnite plugin
  compares the Playnite library with the configured Washabi server, uploads
  only new, incomplete, or changed games in resumable batches, and reconciles
  removals and hidden games (for example against a local instance or
  `https://games.simon-erhardt.de`).
- **Playnite** — desktop game library manager and authoritative source of game
  metadata (title, description, release year, source libraries, critic score,
  date added, store links, completion status, categories, cover art).
  The [DuplicateHider](https://github.com/felixkmh/DuplicateHider) extension
  is a prerequisite: it groups duplicate copies across libraries and hides all
  but one copy.
- **Single user (developer machine)** — runs `scripts/server.py` locally,
  `scripts/sync_playnite.py` manually if needed, `scripts/release.sh` to
  create and push a release version tag, and `scripts/install_plugin.py` to
  install the latest released Playnite plugin locally.
- **GitHub / GitHub Actions** — repository host, CI (tests), Docker image
  publisher, and release publisher (GitHub Releases with the versioned Playnite
  plugin; tag-triggered release workflow).
- **GitHub Container Registry (GHCR)** — stores the published Washabi Docker
  images (`ghcr.io/zeemee7/washabi`), tagged with the commit SHA and `latest`
  by the main workflow and with the release version by the release workflow.
- **External `simon-erhardt.de` integration** — consumes the published Docker
  image, configures `WASHABI_SYNC_TOKEN`, mounts the `/app/data` volume, and
  serves it at `games.simon-erhardt.de`; owned outside this repository.

## Systems and components

```
Playnite (Windows desktop)
  ├── DuplicateHider extension (prerequisite)
  │     └── duplicate copy groups; hides all but one copy per group
  └── playnite/ C# GenericPlugin (Washabi.Playnite.dll + extension.yaml)
        ├── overrides OnLibraryUpdated (after Playnite library/metadata update)
        ├── reads DuplicateHider groups; one canonical visible game per group,
        │     merged source libraries from all copies, hidden games excluded
        ├── GET /api/sync/library → identities + metadataHash/missingMetadata
        │     + syncApiVersion (abort sync if incompatible before any write)
        ├── computes versioned metadataHash per canonical game (fast check)
        ├── uploads new, incomplete, changed games in batches of 25 as zips
        │     (playnite-export.json with MetadataHash + copied covers)
        ├── POST /api/sync/games → upsert batch (adds/updates metadata)
        └── POST /api/sync/reconcile → canonical visible game identities
              (Authorization: Bearer <syncToken>;
               X-Washabi-Sync-Api-Version on every request;
               serverUrl configured locally)
              │
              ▼
Washabi server (scripts/server.py, Python standard library)
  ├── ThreadingHTTPServer on port 80 (Docker) or 8000 (local default)
  ├── static frontend: index.html, styles.css, app.js, assets/, data/
  ├── GET /api/health (public; includes syncApiVersion)
  ├── GET /api/version (public; release version from WASHABI_VERSION, default dev)
  ├── GET /api/sync/library (Bearer token from WASHABI_SYNC_TOKEN;
  │     includes syncApiVersion)
  ├── POST /api/sync/games (Bearer; matching X-Washabi-Sync-Api-Version;
  │     json, multipart, or zip; 426 on version mismatch)
  │     ├── validates batch, adds new games, updates changed/incomplete ones
  │     └── atomically updates <data-dir>/games.json per batch, prunes thumbnails
  ├── POST /api/sync/reconcile (Bearer; matching sync API version header;
  │     JSON identities; hidden entries ignored)
  │     └── removes absent games and prunes unused thumbnails
  └── persistent /app/data volume (external deployment mounts storage)
              │
              ▼
GitHub repository (washabi) + GitHub Actions
  ├── .github/workflows/publish.yml (push to main / manual dispatch):
  │     ├── runs Python unittest suite
  │     └── builds Dockerfile and publishes image to GHCR
  │           ghcr.io/zeemee7/washabi:{latest,<commit-sha>}
  ├── .github/workflows/release.yml (pushed release version tag from release.sh):
  │     ├── validates release version tag and that its commit is on main
  │     ├── runs tests, stamps version into extension.yaml
  │     ├── builds plugin and attaches washabi-playnite-plugin-<tag>.zip
  │     ├── builds Docker image with WASHABI_VERSION=<version> and pushes
  │     │     ghcr.io/zeemee7/washabi:<version>
  │     └── creates GitHub release with generated notes and plugin zip
  └── Dockerfile
        └── python:3.13-alpine running scripts/server.py as non-root user
              │
              ▼
GitHub Container Registry (ghcr.io)
  └── published images: latest, commit SHA, release version tags
              │
              ▼
External simon-erhardt.de deployment (outside this project)
  └── pulls image, mounts /app/data, sets WASHABI_SYNC_TOKEN, routes
      https://games.simon-erhardt.de (DNS/TLS/Traefik)

Browser
  └── static site (index.html, styles.css, app.js, assets/)
        ├── fetches data/games.json (404 or empty library -> marked example games)
        ├── fetches api/version and shows the release version in a fixed viewport badge
        ├── renders poster cards with lazy thumbnails and bottom metadata overlay
        ├── normalized title search, metadata filters, sorting, live count
        ├── clicking a card opens a dialog detail view with all metadata
        └── relative image paths resolved against data/games.json URL
```

### Frontend

- **Technology:** HTML5, CSS3, vanilla JavaScript (native ES modules, no build
  step, no runtime dependencies).
- **Rendering:** `app.js` fetches `data/games.json` on load and renders cards
  into a responsive CSS grid in incremental batches of 60, triggered as an
  `IntersectionObserver` sentinel approaches the viewport (with a fallback to
  render all batches when unsupported). Offscreen cards use
  `content-visibility: auto`. Each card is a 3:4 poster (`aspect-ratio: 3 / 4`)
  filled by the thumbnail (`loading="lazy"`, `decoding="async"`, empty `alt`
  because the title follows in the same card); the example badge, title, release
  year, critic score, and source library chips sit on a semi-transparent overlay
  anchored to the bottom of the thumbnail so the poster ratio stays intact.
  Descriptions are stored in the data but not shown in the overview. Thumbnail
  paths are resolved relative to the `games.json` URL; missing images or load
  errors fall back to `assets/thumbnail-placeholder.svg`. The responsive grid is
  sized to show around 30 cards at 1920x1080 (up to 10 columns in a 1740px
  container) and around 4 cards on a smartphone (two columns). A status message
  reports loading and fetch errors.
- **Game detail view:** each card carries a full-card keyboard-focusable button
  (`aria-haspopup="dialog"`, labelled "View details for …"). Activating it opens
  a native modal `<dialog>` populated from the in-memory game object without
  additional requests, preserving grid scroll, search, filters, and sorting.
  The dialog shows the cover, example badge when applicable, title, full
  description, release year, critic score, completion status, formatted UTC
  date added, source libraries, categories, and store links (only safe
  `http:`/`https:` URLs, opened in a new tab with `noopener noreferrer`), with
  explicit fallbacks for missing values. It closes via its close button,
  Escape, or a backdrop click, locks page scrolling while open, and restores
  focus to the triggering card. The layout is two columns on desktop and stacks
  on narrow screens.
- **Search and filtering:** a labeled search input filters the in-memory game
  list by title, with rendering debounced by 100ms. Titles and search terms are
  lowercased and reduced to Unicode letters and digits. Unquoted search terms
  drop English articles (`a`, `an`, the) and coordinating conjunctions (`for`,
  `and`, `nor`, `but`, `or`, `yet`, `so`); quoted terms keep them. A game matches
  when its normalized title contains the normalized term. A collapsible filter
  panel sets single-select filters for release year, source library, critic
  score (ranges and unrated), date-added year, store link (name or hostname),
  completion status, and category, each including an option for missing values.
  A compact toolbar sorts by title, release year, critic score, or date added in
  ascending or descending order, with missing values last and title as
  tie-breaker. Filter options are rebuilt only when the library loads. The
  count shows visible games, and an empty-state message appears when no titles
  match.
- **Accessibility:** semantic landmarks (`header`, `main`, `footer`), `h1`–`h3`
  heading hierarchy, labeled controls, live status/count announcements, native
  focus support, keyboard-operable cards, a dialog labelled by the game title
  with focus restoration, meaningful image fallbacks, and
  `prefers-reduced-motion` handling.
- **Design:** modern dark neon web app design language aimed at mature gamers
  with large libraries — layered near-black background with subtle neon glows
  and grid overlay, sticky translucent header with gradient divider, bold
  neon-lime primary accent (wasabi brand color) with electric-cyan and magenta
  highlights, system sans-serif typography with monospace labels, raised search
  panel and collapsible filter toolbar with neon focus rings, rounded poster
  cards with bottom metadata overlays and neon hover glow, stylized wasabi root
  SVG logo, compact source chips, and neutral professional copy.
- **Example games:** Doom, Dune 2, and Goblins 3 with example release years,
  critic scores, date-added values, store links, completion statuses,
  categories, and source libraries, marked with an "Example" badge and replaced
  as soon as real games are synchronized.
- **Release version:** on load, `app.js` fetches `GET /api/version` and shows
  `Version <version>` as a fixed, small, muted, reduced-opacity monospace
  badge in the bottom-right viewport corner, visible without scrolling and
  ignoring pointer events. The element stays hidden until the version is
  loaded and if the request fails. In local development the version is `dev`;
  release images bake in `WASHABI_VERSION`.

### Playnite synchronization

- **Playnite plugin:** `playnite/` is the C# `GenericPlugin` "Washabi Sync"
  (author "Simon Erhardt", wasabi-root logo `logo.png`) targeting .NET
  Framework 4.6.2 (`Washabi.Playnite.csproj`, `PlayniteSDK` 6.20.0,
  `extension.yaml` with `Type: GenericPlugin`, `Module:
  Washabi.Playnite.dll`, and `Icon: logo.png`). It adds the Extensions menu
  item "Sync library to Washabi" and overrides `OnLibraryUpdated`, which
  Playnite calls automatically after all library plugins finish updating and
  fetching metadata. It implements Playnite's plugin settings API
  (`HasSettings`, `GetSettings`, `GetSettingsView`) with a standard settings
  view for the server URL and sync token.
- **Duplicates and hidden games:** `DuplicateHiderIntegration.cs` reads the
  running DuplicateHider extension's copy groups via reflection (its
  `GuidToCopies` property, falling back to `Index`). For each group, the
  non-hidden member is the canonical game, and its `sourceLibraries` are the
  case-insensitive union of the sources of all copies in the group (with
  `game.Source.Name`, library plugin name, or `Playnite` as fallback). Groups
  without a visible member and hidden games outside groups are excluded, so
  hidden or removed games are deleted from Washabi during reconciliation.
- **Fast incremental detection:** `LibraryExporter.PrepareGames()` builds the
  canonical visible games and computes a versioned `metadataHash` (`v2`) over
  title, plain-text description, release year, sorted unique source libraries,
  a thumbnail fingerprint (file length + mtime for local covers, URL for remote
  covers, `missing` otherwise), critic score, canonical UTC date added,
  normalized store links, completion status, and sorted unique categories. The
  plugin fetches the library snapshot (`syncApiVersion` plus existing
  identities `id`, `title`, `playniteId`, `metadataHash`, `missingMetadata`)
  via `GET <serverUrl>/api/sync/library`, verifies that the server's sync API
  version matches the plugin's before preparing any game, matches by Playnite
  GUID (title fallback for legacy entries), and uploads only games that are
  missing from Washabi, have `missingMetadata`/no hash, match a changed hash,
  or need their legacy Playnite ID migrated. If the versions differ (or the
  server does not advertise one), synchronization is prevented with no writes
  and the user is notified under Playnite's bell icon.
- **Automatic flow:** `OnLibraryUpdated` runs the sync in the background.
  Games to transfer are batched (25 per zip) as `playnite-export.json` with
  `Id`, `Name`, `Description`, `ReleaseDate`, `SourceLibraries`, `CriticScore`,
  `Added`, `StoreLinks`, `CompletionStatus`, `Categories`, `Thumbnail`, and
  `MetadataHash`, plus `thumbnails/<PlayniteId>.<ext>` copied from
  Playnite's cover files (remote `http(s)` / `data:image/` URLs pass through).
  Each batch is posted with `Content-Type: application/zip` to `POST
  <serverUrl>/api/sync/games` and persisted before the next begins. After all
  uploads, it sends canonical visible identities to `POST
  <serverUrl>/api/sync/reconcile` so the server removes hidden, absent, or
  duplicate hidden games. Every request uses `Authorization: Bearer
  <syncToken>` and `X-Washabi-Sync-Api-Version: <version>`; the server rejects
  write requests whose sync API version header is missing or mismatched with
  HTTP 426 (see
  [0048 — Sync API version compatibility check](decisions/0048-sync-api-version-compatibility.md)). Configuration (`serverUrl`, default
  `https://games.simon-erhardt.de`; `syncToken`) is edited in Playnite's
  standard plugin settings UI and persisted through `LoadPluginSettings` /
  `SavePluginSettings` in the plugin's user data directory; existing
  `config.json` files load automatically, and a legacy `config.json` next to
  the plugin DLL (accepting `url`/`token`) is read once as migration fallback.
  Actions are logged through Playnite's standard `ILogger` (`LogManager`), with
  no separate log file. Errors and missing configuration appear as Playnite
  notifications under the bell icon (stable notification IDs replace previous
  messages; errors are cleared after a successful sync), and a successful
  manual sync adds an informational notification. The plugin never shows
  dialogs or popups for messages. During synchronization it shows
  `Synced <done>/<total> games to Washabi` with a progress bar in Playnite's
  top-panel status area by updating the main view model's progress properties
  through reflection on the UI dispatcher; failures to update the status bar
  are logged once and never break sync. There is no GitHub credential or
  GitHub API dependency in the plugin.
- **HTTP server:** `scripts/server.py` serves the frontend from the repository
  root (frontend files, `assets/`, and the data directory only; no directory
  listings) and exposes `GET /api/health`, `GET /api/version` (public,
  returning `{"version": "..."}` from the `WASHABI_VERSION` environment
  variable, default `dev`), plus the sync API. All sync endpoints
  require the `WASHABI_SYNC_TOKEN` environment variable and matching Bearer
  token; if no token is configured they return 503. Sync API version `1` is
  advertised in the `syncApiVersion` field of `/api/health` and
  `/api/sync/library` and in the `X-Washabi-Sync-Api-Version` header on every
  JSON response; write endpoints require the matching header and return 426
  otherwise.
  - `GET /api/sync/library` returns `{"syncApiVersion", "games":[{"id","title","playniteId","metadataHash","missingMetadata"}]}`.
  - `POST /api/sync/games` accepts a batch as `application/json`,
    `multipart/form-data` (`export` JSON part plus thumbnail files), or
    `application/zip` containing `playnite-export.json` and optional
    `thumbnails/`. Archive paths are restricted to those entries and thumbnail
    suffixes validated. It adds new games and updates existing games (matched
    by Playnite GUID or normalized title) when metadata is missing or the
    metadata hash changed, keeping the readable `id`, copying/changing
    thumbnails, atomically updating `games.json`, pruning stale thumbnails, and
    returning `added`, `updated`, `skipped`, and `total`.
  - `POST /api/sync/reconcile` accepts `application/json` with identities of all
    canonical visible Playnite games (entries marked `Hidden` are ignored),
    removes Washabi games absent from that list, prunes unreferenced
    thumbnails, and returns `removed` and `total`.

  Uploads are bounded by `max_upload_bytes` (default 2 GiB), and sync
  operations are serialized with a lock.
- **Sync CLI:** `scripts/sync_playnite.py` (Python standard library only) is
  shared by the server and remains usable manually with any Playnite JSON
  export: `python3 scripts/sync_playnite.py playnite.json`. It accepts
  `{ "games": [...] }` or a bare array with case-insensitive field names,
  includes `Hidden` filtering, adds new games, updates changed/incomplete ones,
  removes hidden/absent games, and reports added/updated/removed titles.
- **Metadata mapping:** title from `Name`; `id` from a lowercase ASCII slug of
  the title (numeric suffixes for duplicates); `playniteId` from `Id` (the
  Playnite GUID) when present, else `null`; description from HTML
  `Description` stripped to plain text; release year from `ReleaseDate`/
  `ReleaseYear`; `sourceLibraries` from `SourceLibraries`/`Sources`/`Source`
  (strings, lists, or objects with `Name`), deduplicated case-insensitively
  and sorted; `criticScore` from `CriticScore` (0–100 or null); `added` from
  `Added`/`DateAdded` normalized to UTC ISO seconds; `storeLinks` from
  `StoreLinks`/`Links` (`{name, url}`, normalized and sorted); 
  `completionStatus` from `CompletionStatus` (string or object with `Name`);
  `categories` from `Categories` (normalized like source libraries); thumbnail
  from `Thumbnail` (or `CoverImage`) — local files relative to the export are
  copied to `thumbnails/<id>.<ext>`, remote URLs are kept, missing/unsupported
  values become `../assets/thumbnail-placeholder.svg`; `metadataHash` is the
  versioned `v2` SHA-256 fingerprint, accepted from plugin exports when valid
  or computed by the server. Games are sorted case-insensitively by title.
- **Safety:** each batch is validated before writing. Malformed input or a
  game without a title causes a 400 response (or non-zero CLI exit) and leaves
  the existing library and thumbnails untouched. New thumbnail files are
  copied via temp files and atomic renames, and `games.json` is updated with a
  temp file + atomic replace per batch; CLI sync stages the complete
  `thumbnails/` directory and swaps it atomically. Stale thumbnails are pruned
  after updates and during reconciliation, so served files are never
  partially written.

### Data

- **Storage:** generated, git-ignored `data/games.json` containing a `games`
  array plus `data/thumbnails/` images (only `data/.gitkeep` is tracked). In
  Docker these live under `/app/data`, declared as a volume so the external
  deployment can persist them. Fields per game: `id`, `title`, `description`,
  `year`, `sourceLibraries`, `criticScore`, `added`, `storeLinks`,
  `completionStatus`, `categories`, `thumbnail`, `playniteId`, `metadataHash`.
  `thumbnail` is a path relative to `games.json`
  (`thumbnails/<id>.<ext>` or `../assets/thumbnail-placeholder.svg`) or an
  absolute `http(s)`/`data:image/` URL. Description may be empty; year, critic
  score, added date, completion status, and playniteId may be null;
  sourceLibraries, storeLinks (`{name, url}`), and categories are lists
  (possibly empty); thumbnail always has a usable fallback.
- **Repository contents:** no game list or metadata; empty libraries render
  the example games defined in the frontend.
- **Source of truth:** the user's Playnite library, applied automatically over
  HTTP by the extension, or manually by `scripts/sync_playnite.py`.

### Hosting and repository automation

- **Public URL:** <https://games.simon-erhardt.de>. Integration into and
  deployment to `simon-erhardt.de` (including DNS, TLS, reverse proxy, data
  volume, and sync token) are outside this project; it consumes the published
  image.
- **Container image:** `Dockerfile` builds a `python:3.13-alpine` image that
  runs `scripts/server.py` as a non-root user on port 80. It copies
  `index.html`, `styles.css`, `app.js`, `assets/`, `scripts/server.py`, and
  `scripts/sync_playnite.py`; creates and owns `/app/data`, declares it as a
  `VOLUME`, and sets `WASHABI_DATA_DIR=/app/data`. A `WASHABI_VERSION` build
  argument (default `dev`) is exposed as an environment variable so the server
  can report its release version. `.dockerignore` keeps unrelated repository
  files out of the build context.
- **Continuous integration:** `.github/workflows/publish.yml` runs on every
  push to `main` and via `workflow_dispatch`: runs the test suite, builds the
  Playnite plugin in Release configuration with the .NET SDK, then builds the
  image and pushes it to GHCR as `ghcr.io/zeemee7/washabi` tagged `latest` and
  commit SHA.
- **Releases:** `scripts/release.sh` pushes local `main` to the remote and
  creates and pushes a UTC date/time release tag (`YYYYMMDD.HHMMSS.0.0`) on
  its latest commit.
  `.github/workflows/release.yml` validates the tag/commit, runs tests, stamps
  the version into `extension.yaml`, builds the plugin with the version as DLL
  file/informational version, packages it with `extension.yaml`, `logo.png`,
  and `Washabi.Playnite.dll`, builds and pushes the release Docker image with
  `WASHABI_VERSION=<version>` tagged with the release version, and creates a
  GitHub release with the plugin zip attached. The main `Publish` workflow
  keeps publishing `latest` and commit-SHA images with the `dev` version
  default; see
  [0049](decisions/0049-build-release-image-with-version.md).
- **Local Playnite plugin install:** `scripts/install_plugin.py` uses the
  authenticated GitHub CLI (`gh release download`) to fetch the latest GitHub
  release's `washabi-playnite-plugin-<version>.zip`, validates and extracts
  it into a staging directory, and atomically replaces all files in
  `/mnt/c/Users/simon/AppData/Roaming/Playnite/Extensions/washabi-playnite-plugin`
  (overridable with `--target`). Playnite must be closed while installing
  because it locks the plugin DLL; a locked target leaves the existing
  installation untouched and reports an actionable error.
- **Local development:** run `WASHABI_SYNC_TOKEN=<token> python3
  scripts/server.py` (serves <http://localhost:8000>) or build/run the
  container; the Playnite plugin builds with `dotnet build
  playnite/Washabi.Playnite.csproj --configuration Release`.
- **Dependabot:** `.github/dependabot.yml` covers `github-actions`, `pip`,
  `nuget` (`/playnite`), and `docker` weekly with a 4-day cool-down.

## Security

- Exactly one user; no authentication for viewing because the library is
  read-only and non-sensitive, intentionally publicly readable over the
  internet.
- The sync endpoints are write access and require `Authorization: Bearer
  <WASHABI_SYNC_TOKEN>` with constant-time comparison; when the environment
  variable is unset, sync is disabled (503). The token is stored in the local
  Playnite plugin settings and the deployment environment, over HTTPS on the
  public host.
- The image publishing workflow uses the ephemeral `GITHUB_TOKEN` with
  `packages: write`; no long-lived deploy key or server credential is stored
  in the repository.
- The server only serves allowed frontend paths, rejects dotfiles, directory
  listings, path traversal, unexpected archive entries, and unsupported
  thumbnail suffixes; input is validated, untrusted HTML descriptions are
  converted to plain text for `textContent` rendering, and writes are atomic
  under a lock.
- Thumbnails from Playnite are served as static images with the placeholder
  fallback; remote URLs are passed through as-is and loaded by the browser.

## Testing

- `tests/test_app.py` verifies page/static assets without authentication, the
  example-game frontend setup with source libraries, normalized title search
  with stop words and quoted phrases, overview filters/sorting controls and
  metadata fields, the clickable game detail dialog showing all metadata with
  documentation and responsive styles, the subtle fixed-corner release-version
  display visible without scrolling and its `api/version` fetch, that library
  data is
  git-ignored/untracked, and (when a generated library is present) the library
  schema and served local thumbnails.
- `tests/test_server.py` starts `scripts/server.py` against a temporary data
  directory and verifies static serving/path restrictions, `/api/health`,
  `/api/version` returning the configured release version, advertised sync API
  version and rejection of missing/mismatched version
  headers without writes, auth/disabled states, library identity listing with
  metadata hashes and `missingMetadata`, incremental JSON/multipart/zip
  additions and updates, extended metadata storage, plugin-supplied hash
  change detection, resumable batches, hidden-game handling, reconciliation
  and stale thumbnail cleanup, atomic rejection of invalid input, and archive
  traversal rejection.
- `tests/test_sync_playnite.py` verifies sync behavior: adding missing,
  updating changed/incomplete games, release year/source library/extended
  metadata mapping (critic score, added, store links, completion status,
  categories), hidden game exclusion/removal, GUID identity across renames,
  reconciliation, idempotent/resumable `add_games`, thumbnail
  copy/update/pruning, remote thumbnails and placeholder fallback, duplicate
  slugs, atomic failure on invalid input, and CLI reports.
- `tests/test_plugin.py` verifies the manifest, logo, settings UI, SDK
  references, `OnLibraryUpdated`, DuplicateHider integration, metadata hash
  computation (`v2`), extended export fields, zip batches, reconcile,
  sync API compatibility check before any upload/reconcile and matching
  server/plugin version constants, Dockerfile volume and `WASHABI_VERSION`
  build argument, and publish/release workflows including the versioned
  release Docker image build.
- `tests/test_release.py` verifies release version validation, manifest
  stamping, and `scripts/release.sh`.
- `tests/test_install_plugin.py` verifies the default install target, GitHub
  CLI download invocation and error handling, safe extraction, full
  replacement of the target directory, and downloading/installing the latest
  release with a fake `gh` runner.

## Relationships to decisions

- [0001 — Static web app without a framework](decisions/0001-static-web-app-without-framework.md)
- [0002 — JSON file as game data source](decisions/0002-json-file-as-data-source.md)
- [0003 — No authentication for a single user](decisions/0003-no-authentication.md)
- [0004 — Client-side fuzzy title search (obsolete)](decisions/obsolete/0004-client-side-fuzzy-title-search.md)
- [0005 — Retro terminal design and gamer-oriented language (obsolete)](decisions/obsolete/0005-retro-terminal-design-for-nerdy-gamers.md)
- [0006 — Dependabot for dependency updates](decisions/0006-dependabot-for-dependency-updates.md)
- [0007 — Playnite sync via offline JSON export (obsolete)](decisions/obsolete/0007-playnite-sync-via-offline-json-export.md)
- [0008 — Playnite metadata mapping and full-replacement sync (obsolete)](decisions/obsolete/0008-playnite-metadata-mapping.md)
- [0009 — Thumbnails as static files with placeholder fallback](decisions/0009-thumbnails-as-static-files.md)
- [0010 — Automatic Playnite sync via GitHub commits (obsolete)](decisions/obsolete/0010-automatic-playnite-sync-via-github.md)
- [0011 — Hosting on games.simon-erhardt.de behind existing Traefik (obsolete)](decisions/obsolete/0011-hosting-on-games-subdomain-behind-traefik.md)
- [0012 — Publish a Docker image to GitHub Container Registry](decisions/0012-publish-docker-image-to-github.md)
- [0013 — Playnite integration as a C# generic plugin](decisions/0013-playnite-csharp-generic-plugin.md)
- [0014 — Incremental game card rendering for large libraries](decisions/0014-incremental-game-card-rendering.md)
- [0015 — Refined dark design for mature gamers (obsolete)](decisions/obsolete/0015-refined-dark-design-for-mature-gamers.md)
- [0016 — Example games for an empty library](decisions/0016-example-games-for-empty-library.md)
- [0017 — Keep game data out of repository](decisions/0017-keep-game-data-out-of-repository.md)
- [0018 — Provide the Playnite plugin as a GitHub Actions artifact (obsolete)](decisions/obsolete/0018-playnite-plugin-as-github-artifact.md)
- [0019 — TrunkVer release tags and automated GitHub releases (obsolete)](decisions/obsolete/0019-trunkver-release-tags-and-automated-github-releases.md)
- [0020 — Map the TrunkVer release tag to a numeric Playnite plugin version (obsolete)](decisions/obsolete/0020-playnite-plugin-version-mapping.md)
- [0021 — Tag the release Docker image from the commit-SHA image build (obsolete)](decisions/obsolete/0021-docker-release-image-retagged-from-main-build.md)
- [0022 — HTTP sync endpoint in the Washabi server](decisions/0022-http-sync-endpoint-in-washabi-server.md)
- [0023 — Python standard-library HTTP server replacing nginx](decisions/0023-python-stdlib-http-server.md)
- [0024 — Incremental, resumable Playnite synchronization (obsolete)](decisions/obsolete/0024-incremental-resumable-playnite-sync.md)
- [0025 — Stable Playnite game identity for incremental sync](decisions/0025-stable-playnite-game-identity.md)
- [0026 — Release versions without source or build references (obsolete)](decisions/obsolete/0026-release-versions-without-source-or-build-references.md)
- [0027 — Release version as UTC date and time](decisions/0027-release-version-as-utc-date-and-time.md)
- [0028 — Configure the Playnite plugin in Playnite's settings UI](decisions/0028-playnite-plugin-settings-in-playnite-ui.md)
- [0029 — Playnite plugin branding and shared project logo](decisions/0029-playnite-plugin-branding-and-logo.md)
- [0030 — Release version in the Playnite DLL file version](decisions/0030-playnite-dll-file-version.md)
- [0031 — Game metadata schema with release year and source libraries (obsolete)](decisions/obsolete/0031-game-metadata-schema.md)
- [0032 — Use DuplicateHider results for duplicates and hidden games](decisions/0032-duplicatehider-source-merging.md)
- [0033 — Metadata fingerprint for incremental updates (obsolete)](decisions/obsolete/0033-metadata-fingerprint-for-incremental-updates.md)
- [0034 — Local Playnite plugin install script](decisions/0034-local-playnite-plugin-install-script.md)
- [0035 — Playnite-native logging and notifications](decisions/0035-playnite-native-logging-and-notifications.md)
- [0036 — Playnite status bar progress via the main view model](decisions/0036-playnite-status-bar-progress.md)
- [0037 — Normalized title search with stop words and quoted phrases](decisions/0037-normalized-title-search.md)
- [0038 — Modern dark neon UI design](decisions/0038-modern-dark-neon-ui.md)
- [0039 — Overview cards omit game descriptions](decisions/0039-overview-cards-omit-descriptions.md)
- [0040 — Playnite-ratio thumbnail cards with metadata overlay](decisions/0040-playnite-ratio-thumbnail-cards-with-metadata-overlay.md)
- [0041 — Responsive overview grid density](decisions/0041-responsive-overview-grid-density.md)
- [0042 — Extended game metadata schema](decisions/0042-extended-game-metadata-schema.md)
- [0043 — Overview filters and sorting](decisions/0043-overview-filters-and-sorting.md)
- [0044 — Metadata hash v2 for extended metadata](decisions/0044-metadata-hash-v2.md)
- [0045 — Default sort by date added descending](decisions/0045-default-sort-by-date-added-descending.md)
- [0046 — Release script pushes main before tagging](decisions/0046-release-script-pushes-main-before-tagging.md)
- [0047 — Game detail view as an accessible modal dialog](decisions/0047-game-detail-view.md)
- [0048 — Sync API version compatibility check](decisions/0048-sync-api-version-compatibility.md)
- [0049 — Build the release Docker image with the release version baked in](decisions/0049-build-release-image-with-version.md)
- [0050 — Show the release version subtly in the footer via an API endpoint](decisions/0050-version-in-footer-via-version-endpoint.md)
- [0051 — Keep the release version visible in a fixed viewport corner](decisions/0051-fixed-corner-version-badge.md)
