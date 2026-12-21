# 0021 — Tag the release Docker image from the commit-SHA image build

## Context

The requirements state that Docker images associated with a release are
tagged with the release version. Game library data (`data/games.json` and
`data/thumbnails/`) is generated during the `Sync and Publish` workflow from
the Playnite import bundle and is deliberately not committed to the repository
(decision 0017). A release workflow triggered by a tag checks out a clean
commit without that generated data, so building the Docker image there would
produce an empty library unless the data were persisted elsewhere.

## Options

- **Rebuild the Docker image in the release workflow from the tagged commit**
  - Pros: the release workflow is self-contained and builds again from source.
  - Cons: the generated game data is absent in a fresh checkout, so the
    released image would show only the marked example games.
- **Persist generated game data between workflows (data branch, artifact, or
  cache) and rebuild the release image from it**
  - Pros: the release image can be rebuilt from source at tag time.
  - Cons: adds a long-lived data store or artifacts with expiry and race
    conditions; a data branch contradicts keeping game data out of the
    repository; duplicates the image build.
- **Retag the commit-SHA image already published by the `Sync and Publish`
  workflow for the tagged commit**
  - Pros: reuses the exact image built with the synchronized game data;
    `docker buildx imagetools create` publishes a new tag without rebuilding
    or pulling layers; the tagged commit is on `main`, so the source image is
    expected to exist; no game data leaves the build workflow.
  - Cons: the release depends on the main workflow having successfully
    published the commit image first, so the release workflow waits and retries
    for a bounded time; the Docker release image is not rebuilt on the release
    workflow's runner.

## Decision

The `Sync and Publish` workflow continues to publish
`ghcr.io/zeemee7/washabi:latest` and
`ghcr.io/zeemee7/washabi:<commit-sha>` on every push to `main`. The release
workflow logs in to GitHub Container Registry, waits up to five minutes for
the tagged commit's image to exist, and then tags it with the release version using `docker buildx imagetools create --tag
ghcr.io/zeemee7/washabi:$<tag> ghcr.io/zeemee7/washabi:<commit-sha>`.
Release images therefore contain the latest synchronized library for that
commit and carry the release version required by the deployment contract.

> **Update (obsolete):** Generated game data no longer lives in the Docker
> image; it is stored in the persistent `/app/data` volume of the running
> server ([0022](../0022-http-sync-endpoint-in-washabi-server.md)). The release
> image is still retagged from the commit-SHA image published by `Publish`,
> which now contains only application code.
>
> **Obsolete (2026-12-21):** Retagging a commit-SHA image cannot carry the
> release version into the image, which is now required so the app can show its
> release version. The release workflow builds the release-tagged image itself
> with the version baked in; see
> [0049 — Build the release Docker image with the release version baked in](../0049-build-release-image-with-version.md).
