# Architecture

## Overview

washabi is a static single-page web application that presents one user's game
library in the browser. There is no backend application logic, database, or
authentication. The repository contains no game list or metadata: the library
data and thumbnail images (`data/games.json`, `data/thumbnails/`) are
generated during the build from the user's Playnite library through GitHub
and GitHub Actions, and are not committed. The site is packaged as an nginx
Docker image and published to GitHub Container Registry (GHCR); integration
into and deployment to `simon-erhardt.de` (serving it at
<https://games.simon-erhardt.de>) are outside this project. When no data is
available, the frontend shows three marked example games.

## Actors

- **Single user (viewer)** — opens `https://games.simon-erhardt.de` in a web
  browser from any device. No login is required.
- **Single user (Playnite on Windows)** — opens Playnite; its schedule/library
  update fetches library games and metadata, then the washabi Playnite
  extension automatically sends the library to GitHub.
- **Playnite** — desktop game library manager and authoritative source of game
  metadata (name, description, genres, release date, cover art).
- **Single user (developer machine)** — runs `scripts/release.sh` to create
  and push a TrunkVer release tag.
- **GitHub / GitHub Actions** — repository host, CI (tests), sync runner,
  Docker image publisher, and release publisher (GitHub Releases with the
  versioned Playnite plugin; tag-triggered release workflow).
- **GitHub Container Registry (GHCR)** — stores the published washabi Docker
  images (`ghcr.io/zeemee7/washabi`), tagged with the commit SHA and `latest`
  by the main workflow and with the TrunkVer release version by the release
  workflow.
- **External `simon-erhardt.de` integration** — consumes the published Docker
  image and serves it at `games.simon-erhardt.de`; owned outside this
  repository.

## Systems and components

```
Playnite (Windows desktop)
  └── playnite/ C# GenericPlugin (Washabi.Playnite.dll + extension.yaml)
        ├── overrides OnLibraryUpdated (after Playnite library/metadata update)
        ├── builds export bundle: playnite-export.json + copied covers
        └── commits bundle under import/ to GitHub via Git Data API (PAT in plugin config.json)
              │
              ▼
GitHub repository (washabi) + GitHub Actions (.github/workflows/publish.yml)
  ├── on push to main / manual dispatch:
  │     ├── if import/playnite-export.json exists:
  │     │     ├── scripts/sync_playnite.py import/playnite-export.json
  │     │     │     └── maps metadata, atomically writes data/games.json + data/thumbnails/ (git-ignored)
  │     │     ├── removes import/, runs Python unittest suite
  │     │     └── commits removal of import/ and pushes (game data is never committed)
  │     ├── runs tests (when no import)
  │     └── builds Dockerfile (working tree includes generated data/) and publishes image to GHCR
  │           ghcr.io/zeemee7/washabi:{latest,<commit-sha>}
  ├── on pushed TrunkVer tag (from scripts/release.sh on the developer machine):
  │     .github/workflows/release.yml
  │     ├── validates TrunkVer tag and that its commit is on main
  │     ├── runs tests, stamps derived numeric Playnite version into extension.yaml
  │     ├── builds plugin and attaches washabi-playnite-plugin-<tag>.zip to GitHub release
  │     ├── retags commit-SHA image to ghcr.io/zeemee7/washabi:<trunkver>
  │     └── creates GitHub release with generated notes and downloadable plugin zip
  └── Dockerfile
        └── nginx:1.31.11-alpine image serving static files on port 80
              │
              ▼
GitHub Container Registry (ghcr.io)
  └── published images: latest, commit SHA, TrunkVer release tags
              │
              ▼
External simon-erhardt.de deployment (outside this project)
  └── pulls image, routes https://games.simon-erhardt.de (DNS/TLS/Traefik)

Browser
  └── static site (index.html, styles.css, app.js, assets/, optional data/)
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
  passed through). It then creates one commit under `import/` using the GitHub
  Git Data API (blobs uploaded with bounded concurrency, tree, commit, ref
  update). Configuration (`githubToken`, optional `repository`, `branch`) is
  read from `config.json` in the plugin's user data directory
  (`GetPluginUserDataPath()`), with a fallback next to the plugin DLL; the
  token is a fine-grained PAT with `contents: write`. Failures are logged to
  `sync.log` in the plugin user data directory and via Playnite's logger, and
  never block Playnite with dialogs.
- **GitHub Actions sync:** a push containing `import/playnite-export.json`
  triggers `.github/workflows/publish.yml`. The workflow runs
  `python3 scripts/sync_playnite.py import/playnite-export.json`, removes
  `import/`, runs the test suite, commits only the removal of `import/` with
  the workflow token, pushes, and publishes the updated working tree as a
  Docker image. The generated `data/games.json` and `data/thumbnails/` are
  git-ignored and never committed.
- **Sync CLI:** `scripts/sync_playnite.py` (Python standard library only) is
  still usable manually with any Playnite JSON export:
  `python3 scripts/sync_playnite.py playnite.json`. It accepts
  `{ "games": [...] }` or a bare array with case-insensitive field names.
- **Sync semantics:** the Playnite dataset is authoritative and the sync is a
  full replacement of `data/games.json` and `data/thumbnails/`. Games only in
  Playnite are added, games only in the old washabi file are removed, and
  metadata of retained games is updated. The CLI reports added/updated/removed
  titles.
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
  without a title causes a non-zero exit and leaves the existing library and
  thumbnails untouched. JSON and the entire `thumbnails/` directory are staged
  in temp paths, swapped via atomic renames, and restored on failure so the
  served files are never partially written; unused thumbnail files are pruned.

### Data

- **Storage:** generated, git-ignored `data/games.json` containing a `games`
  array plus `data/thumbnails/` images (only `data/.gitkeep` is tracked).
  Fields per game: `id`, `title`, `genre`, `year`, `description`, `thumbnail`.
  `thumbnail` is a path relative to `games.json` (`thumbnails/<id>.<ext>` or
  `../assets/thumbnail-placeholder.svg`) or an absolute
  `http(s)`/`data:image/` URL. Genre and description may be empty, year may be
  null, and thumbnail always has a usable fallback.
- **Repository contents:** no game list or metadata; empty libraries render
  the example games defined in the frontend.
- **Source of truth:** the user's Playnite library, applied automatically by
  the extension + workflow, or manually by `scripts/sync_playnite.py`.

### Hosting and repository automation

- **Public URL:** <https://games.simon-erhardt.de>. The integration into and
  deployment to `simon-erhardt.de` (including DNS, TLS, and reverse proxy
  configuration) are outside this project; it consumes the published image.
- **Container image:** `Dockerfile` builds an `nginx:1.31.11-alpine` image that
  serves the static site on port 80 from `/usr/share/nginx/html` (`index.html`,
  `styles.css`, `app.js`, `assets/`, `data/`). `.dockerignore` keeps unrelated
  repository files out of the build context.
- **Continuous integration:** `.github/workflows/publish.yml` runs on every push
  to `main` and via `workflow_dispatch`: syncs a Playnite import if present,
  runs tests, then builds the image and pushes it to GitHub Container Registry
  as `ghcr.io/zeemee7/washabi` tagged `latest` and with the commit SHA.
- **Releases:** `scripts/release.sh` fetches the latest commit on `main`,
  creates a [TrunkVer](https://trunkver.org) tag
  `<UTC timestamp>.0.0-g<short-sha>-local`, and pushes it.
  `.github/workflows/release.yml` triggers on those tags, validates the tag and
  that the tagged commit is on `main`, runs tests, derives a valid .NET
  extension version (`YYYY.MM.DD.HHMMSS`) from the tag timestamp, stamps and
  builds the Playnite plugin, packages it with `extension.yaml`,
  `Washabi.Playnite.dll`, and `Playnite.SDK.dll`, retags the commit-SHA Docker
  image with the release version (so the generated game data is preserved), and
  creates a GitHub release with the plugin zip attached via `gh release create`.
  Both workflows use the workflow `GITHUB_TOKEN` with `contents: write` and
  `packages: write` permissions; no deployment secrets are needed.
- **Local development:** any static file server works, e.g.
  `python3 -m http.server 8000`. The container can be built and run locally
  with `docker build -t washabi .` and `docker run --rm -p 8080:80 washabi`.
  The Playnite plugin builds with `dotnet build playnite/Washabi.Playnite.csproj
  --configuration Release`.
- **Dependabot:** `.github/dependabot.yml` covers `github-actions`, `pip`,
  `nuget` (`/playnite`), and `docker` weekly, each with a 4-day cool-down
  (`cooldown.default-days: 4`). No third-party runtime dependencies exist for
  the frontend.

## Security

- Exactly one user; no authentication is implemented by design because the
  library is read-only and non-sensitive, and is now intentionally publicly
  readable over the internet.
- The Playnite GitHub PAT is stored only in the local plugin `config.json`
  (plugin user data directory, or legacy location next to the plugin DLL) and
  needs only `contents: write` on the washabi repository.
- The image publishing workflow uses the ephemeral `GITHUB_TOKEN` with
  `contents: write` and `packages: write` permissions; no long-lived deploy SSH
  key or server credential is stored in the repository. Access control for
  pulling the published image is configurable on the GHCR package.
- The sync CLI validates input, converts untrusted HTML descriptions to plain
  text for `textContent` rendering, restricts copied thumbnail file suffixes,
  derives thumbnail destination names from generated slugs (no path traversal),
  and writes atomically.
- Thumbnails from Playnite are served as static images with the placeholder
  fallback; remote URLs are passed through as-is and loaded by the browser.

## Testing

- `tests/test_app.py` starts a temporary static server and verifies page and
  static assets without authentication, the example-game frontend setup, that
  library data is git-ignored/untracked, and (when a generated library is
  present) the library schema and served local thumbnails.
- `tests/test_sync_playnite.py` verifies Playnite sync behavior: add/update/
  remove, metadata normalization, thumbnail copying, remote thumbnails and
  placeholder fallback, stale thumbnail cleanup, duplicate slugs, atomic
  failure on invalid input, and the CLI report.
- `tests/test_plugin.py` verifies the Playnite manifest declares a
  `GenericPlugin` DLL with a valid .NET version, no PowerShell script extension
  remains, the C# project references `PlayniteSDK` and `OnLibraryUpdated`, the
  example config has the expected fields, and the publish/release workflows
  provide the commit-SHA image, tag-triggered release, plugin zip, release
  version image tag, and GitHub release.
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
- [0010 — Automatic Playnite sync via GitHub commits](decisions/0010-automatic-playnite-sync-via-github.md)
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
