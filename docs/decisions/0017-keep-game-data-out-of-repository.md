# 0017 — Keep game data out of the repository

## Context

The requirements now state that the list of games and their metadata are not
part of the repository. Previously `data/games.json` and
`data/thumbnails/` were committed, and the GitHub Actions workflow committed
the synchronized library back to `main` after each Playnite import.

## Options

- **Keep committing synced library data to a separate branch or repository**
  - Pros: data remains versioned and available after checkout.
  - Cons: still stores the game list in a repository, adds synchronization
    complexity, and requires bridging credentials or branch logic.
- **Commit data during sync but exclude it from history later**
  - Pros: minimal workflow changes.
  - Cons: does not satisfy the requirement; history and current tree still
    contain metadata, and every sync keeps committing it.
- **Treat `data/games.json` and `data/thumbnails/` as build artifacts**
  - Pros: the repository contains only application code; the sync still
    produces the complete static site for the Docker image; the image
    published to GHCR is built from the working tree after sync, so deployment
    keeps working unchanged. Local development works without data because the
    frontend falls back to examples.
  - Cons: game data is only stored in the published container image (and on
    the user's Playnite machine); developers must run the sync locally to see
    real games; the import bundle removal still needs its own commit.

## Decision

Git-ignore `data/games.json` and `data/thumbnails/` and keep only
`data/.gitkeep` so the data directory exists in the repository and Docker
build context. The sync script and GitHub Actions workflow continue to
generate the JSON and thumbnails for the Docker build, but the workflow no
longer stages or commits them. It only commits the removal of the temporary
`import/` bundle (`chore: Remove Playnite import bundle`). The published
Docker image includes the synchronized library, so the deployed site shows
real games; any build without data shows the example games from decision
0016. Existing tests validate the library schema and local thumbnails only
when a generated library is present.

> **Update:** Game data is now stored in a persistent runtime data volume
> (`/app/data`) instead of being baked into the Docker image by CI; it remains
> absent from the repository. See
> [0022 — HTTP sync endpoint in the Washabi server](0022-http-sync-endpoint-in-washabi-server.md).
