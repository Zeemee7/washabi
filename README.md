# Washabi

**Washabi** — from the South German “Was habe ich?” (“What do I have?”) — is a
small web application for viewing a personal game library in the browser. It is
designed for mature gamers with a serious interest in gaming and a large
library: a modern dark interface with bold neon highlights puts cover art and
titles first (metadata sits in a bottom overlay on Playnite-proportioned poster
cards), and
title search, metadata filters, and sorting handle up to thousands of games as
you type, ignoring case, punctuation, and common filler words in titles (or
preserving them when quoted).

Each game has a title, description, thumbnail, release year, source libraries
(for example Steam, GOG, or Epic), critic score, date added, store links,
completion status, and categories. Clicking a game opens a detail dialog with
all of its metadata, including the full description, date added, completion
status, store links, and categories. The overview filters by every metadata field
except title, description, and thumbnail, and can sort by title, release year,
critic score, or date added (most recently added first by default). No game list or metadata is
stored in the repository; until the library is synchronized, the page shows
three marked example games (Doom, Dune 2, Goblins 3). The library is
synchronized automatically from the user's
[Playnite](https://github.com/JosefNemec/Playnite) library by the C# Playnite
plugin **Washabi Sync**, configured in Playnite's standard settings UI. Using
the results of Playnite's
[DuplicateHider](https://github.com/felixkmh/DuplicateHider) extension, duplicate
copies are merged into one game with multiple source libraries while hidden
games are removed. Only new, incomplete, or changed games are sent over HTTP in
incremental, resumable batches to the Washabi server, whether it runs locally
or at `games.simon-erhardt.de`, and removed games are reconciled. Before any
upload, the plugin verifies that the server's sync API version matches its
own and aborts with a Playnite notification if they are incompatible. The server
stores the library in a persistent data volume. Releases are triggered from the
developer machine with a UTC date-and-time based release version tag and
publish a GitHub release with the versioned Playnite extension plus a
release-tagged Docker image. The app shows its release version as subtle
information in a fixed corner of the viewport, visible without scrolling.

The app is publicly available at <https://games.simon-erhardt.de> as part of
the `simon-erhardt.de` server; integrating and deploying it there is handled
outside this repository, which provides the Docker image. There is no
authentication for viewing: it is built for a single user and read-only data;
the HTTP sync endpoint is protected by a shared token.

## Documentation

- [Setup](docs/setup.md)
- [Architecture](docs/architecture.md)
- [Decisions](docs/decisions/)
  - [Static web app without a framework](docs/decisions/0001-static-web-app-without-framework.md)
  - [JSON file as game data source](docs/decisions/0002-json-file-as-data-source.md)
  - [No authentication for a single user](docs/decisions/0003-no-authentication.md)
  - [Client-side fuzzy title search (obsolete)](docs/decisions/obsolete/0004-client-side-fuzzy-title-search.md)
  - [Retro terminal design and gamer-oriented language (obsolete)](docs/decisions/obsolete/0005-retro-terminal-design-for-nerdy-gamers.md)
  - [Dependabot for dependency updates](docs/decisions/0006-dependabot-for-dependency-updates.md)
  - [Playnite sync via offline JSON export (obsolete)](docs/decisions/obsolete/0007-playnite-sync-via-offline-json-export.md)
  - [Playnite metadata mapping and full-replacement sync (obsolete)](docs/decisions/obsolete/0008-playnite-metadata-mapping.md)
  - [Thumbnails as static files with placeholder fallback](docs/decisions/0009-thumbnails-as-static-files.md)
  - [Automatic Playnite sync via GitHub commits (obsolete)](docs/decisions/obsolete/0010-automatic-playnite-sync-via-github.md)
  - [Hosting on games.simon-erhardt.de behind existing Traefik (obsolete)](docs/decisions/obsolete/0011-hosting-on-games-subdomain-behind-traefik.md)
  - [Publish a Docker image to GitHub Container Registry](docs/decisions/0012-publish-docker-image-to-github.md)
  - [Playnite integration as a C# generic plugin](docs/decisions/0013-playnite-csharp-generic-plugin.md)
  - [Incremental game card rendering for large libraries](docs/decisions/0014-incremental-game-card-rendering.md)
  - [Refined dark design for mature gamers (obsolete)](docs/decisions/obsolete/0015-refined-dark-design-for-mature-gamers.md)
  - [Example games for an empty library](docs/decisions/0016-example-games-for-empty-library.md)
  - [Keep game data out of repository](docs/decisions/0017-keep-game-data-out-of-repository.md)
  - [Provide the Playnite plugin as a GitHub Actions artifact (obsolete)](docs/decisions/obsolete/0018-playnite-plugin-as-github-artifact.md)
  - [TrunkVer release tags and automated GitHub releases (obsolete)](docs/decisions/obsolete/0019-trunkver-release-tags-and-automated-github-releases.md)
  - [Map the TrunkVer release tag to a numeric Playnite plugin version (obsolete)](docs/decisions/obsolete/0020-playnite-plugin-version-mapping.md)
  - [Tag the release Docker image from the commit-SHA image build (obsolete)](docs/decisions/obsolete/0021-docker-release-image-retagged-from-main-build.md)
  - [HTTP sync endpoint in the Washabi server](docs/decisions/0022-http-sync-endpoint-in-washabi-server.md)
  - [Python standard-library HTTP server replacing nginx](docs/decisions/0023-python-stdlib-http-server.md)
  - [Incremental, resumable Playnite synchronization (obsolete)](docs/decisions/obsolete/0024-incremental-resumable-playnite-sync.md)
  - [Stable Playnite game identity for incremental sync](docs/decisions/0025-stable-playnite-game-identity.md)
  - [Release versions without source or build references (obsolete)](docs/decisions/obsolete/0026-release-versions-without-source-or-build-references.md)
  - [Release version as UTC date and time](docs/decisions/0027-release-version-as-utc-date-and-time.md)
  - [Configure the Playnite plugin in Playnite's settings UI](docs/decisions/0028-playnite-plugin-settings-in-playnite-ui.md)
  - [Playnite plugin branding and shared project logo](docs/decisions/0029-playnite-plugin-branding-and-logo.md)
  - [Release version in the Playnite DLL file version](docs/decisions/0030-playnite-dll-file-version.md)
  - [Game metadata schema with release year and source libraries (obsolete)](docs/decisions/obsolete/0031-game-metadata-schema.md)
  - [Use DuplicateHider results for duplicates and hidden games](docs/decisions/0032-duplicatehider-source-merging.md)
  - [Metadata fingerprint for incremental updates (obsolete)](docs/decisions/obsolete/0033-metadata-fingerprint-for-incremental-updates.md)
  - [Local Playnite plugin install script](docs/decisions/0034-local-playnite-plugin-install-script.md)
  - [Playnite-native logging and notifications](docs/decisions/0035-playnite-native-logging-and-notifications.md)
  - [Playnite status bar progress via the main view model](docs/decisions/0036-playnite-status-bar-progress.md)
  - [Normalized title search with stop words and quoted phrases](docs/decisions/0037-normalized-title-search.md)
  - [Modern dark neon UI design](docs/decisions/0038-modern-dark-neon-ui.md)
  - [Overview cards omit game descriptions](docs/decisions/0039-overview-cards-omit-descriptions.md)
  - [Playnite-ratio thumbnail cards with metadata overlay](docs/decisions/0040-playnite-ratio-thumbnail-cards-with-metadata-overlay.md)
  - [Responsive overview grid density](docs/decisions/0041-responsive-overview-grid-density.md)
  - [Extended game metadata schema](docs/decisions/0042-extended-game-metadata-schema.md)
  - [Overview filters and sorting](docs/decisions/0043-overview-filters-and-sorting.md)
  - [Metadata hash v2 for extended metadata](docs/decisions/0044-metadata-hash-v2.md)
  - [Default sort by date added descending](docs/decisions/0045-default-sort-by-date-added-descending.md)
  - [Release script pushes main before tagging](docs/decisions/0046-release-script-pushes-main-before-tagging.md)
  - [Game detail view as an accessible modal dialog](docs/decisions/0047-game-detail-view.md)
  - [Sync API version compatibility check](docs/decisions/0048-sync-api-version-compatibility.md)
  - [Build the release Docker image with the release version baked in](docs/decisions/0049-build-release-image-with-version.md)
  - [Show the release version subtly in the footer via an API endpoint](docs/decisions/0050-version-in-footer-via-version-endpoint.md)
  - [Keep the release version visible in a fixed viewport corner](docs/decisions/0051-fixed-corner-version-badge.md)
- [Requirements](requirements.md)
