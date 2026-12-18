# 0010 — Automatic Playnite sync via GitHub commits

> **Obsolete:** Replaced by
> [0022 — HTTP sync endpoint in the washabi server](../0022-http-sync-endpoint-in-washabi-server.md).
> Synchronization now goes directly to the washabi server over authenticated
> HTTP instead of committing an import bundle to GitHub and rebuilding the
> Docker image through GitHub Actions. The automatic `OnLibraryUpdated`
> trigger and the Playnite plugin architecture remain valid.

## Context

The requirements now demand that synchronization happens automatically without
user interaction when the user opens Playnite, after all libraries have been
updated and metadata providers are done. The previous workflow required the
user to export a JSON file from Playnite and run the Python sync CLI manually.
The web app is static, versioned on GitHub, and its Docker image is published
by GitHub Actions.

## Options

- **Add a backend sync API on the `simon-erhardt.de` server**
  - Pros: Playnite could upload directly; server could update files without
    GitHub involvement.
  - Cons: requires a new authenticated service, persistent storage, a new
    deployment unit, and token/secret management on the server. Contradicts
    the project's deliberately serverless static architecture.
- **Push directly from Playnite to the server via SSH/SFTP**
  - Pros: no GitHub round-trip.
  - Cons: requires SSH credentials and tooling on the Playnite Windows machine,
    bypasses tests and version history, couples the extension to server paths,
    and makes rollback harder.
- **Commit an import bundle from Playnite to GitHub; let Actions run the sync**
  - Pros: no new backend or server secret; reuses the existing Python mapping,
    validation, atomic writes, and tests as the single source of truth; keeps
    an auditable history; one atomic Git commit per sync; Playnite only needs
    outbound HTTPS and a fine-grained token.
  - Cons: requires internet access from Playnite, a fine-grained GitHub token
    stored in local `config.json`, and asynchronous completion through Actions
    (a few seconds to a minute after Playnite updates).

## Decision

The Playnite script extension defines an `OnLibraryUpdated` handler that runs
automatically after Playnite finishes updating libraries and metadata. It
builds an export bundle containing raw game records and copied cover images,
then commits the bundle under `import/` in one atomic commit using the GitHub
Git Data API. A push to `import/**` triggers the repository's GitHub Actions
workflow, which runs `scripts/sync_playnite.py` (keeping all metadata mapping
and validation in one place), commits `data/games.json` and
`data/thumbnails/`, removes `import/`, runs the tests, and publishes the site's
Docker image to GitHub Container Registry.

Configuration lives in `playnite/config.json` next to the extension module
(git-ignored): a fine-grained PAT with `contents: write` for the repository,
plus optional `repository` and `branch` overrides. The token stays on the
user's machine. Errors are written to `playnite/sync.log` instead of showing
blocking dialogs; a manual "Sync library to washabi" menu item and the
existing offline export/CLI remain available for fallback.


> **Update:** The extension is now a C# `GenericPlugin` instead of a
> PowerShell script extension; the automatic `OnLibraryUpdated` flow, GitHub
> commit sync, and menu actions are preserved. Configuration and logs live in
> the plugin user data directory, with a legacy fallback next to the DLL. See
> [0013 — Playnite integration as a C# generic plugin](0013-playnite-csharp-generic-plugin.md).

> **Update:** The Actions workflow still syncs the import bundle and builds
> the Docker image, but no longer commits `data/games.json` or
> `data/thumbnails/`; it only commits removal of `import/`. See
> [0017 — Keep game data out of the repository](0017-keep-game-data-out-of-repository.md).
