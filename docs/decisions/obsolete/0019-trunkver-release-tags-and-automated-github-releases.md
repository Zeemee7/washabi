> **Obsolete:** The release versioning and tag format were superseded by
> [0026 — Release versions without source or build references](../0026-release-versions-without-source-or-build-references.md).
> Requirements now define the release version as `<UTC timestamp>.0.0` without
> the TrunkVer source and build references. The tag-triggered release workflow
> and automated GitHub release remain valid.

# 0019 — TrunkVer release tags and automated GitHub releases

## Context

The requirements now define a release process: a release script on the
developer machine creates and pushes a TrunkVer tag on the latest commit on
`main`, every pushed TrunkVer tag creates a GitHub release, all release
artifacts are downloadable from the release page, Docker images for a release
are tagged with the release version, and the Playnite extension is a release
artifact whose version matches the release version. Previously the Playnite
plugin was only uploaded as an ephemeral GitHub Actions artifact (obsolete
decision 0018) and images were tagged only with `latest` and the commit SHA.

## Options

- **Create tags and GitHub releases manually in the GitHub UI**
  - Pros: no additional scripts or workflows; zero code.
  - Cons: error-prone tag naming, releases can drift from the tagged commit,
    and the requirement explicitly asks for a release script on the developer
    machine.
- **Publish a release on every push to `main` automatically**
  - Pros: no developer action required.
  - Cons: creates a release for every sync or chore commit, which does not
    match the requirement that a developer explicitly triggers releases; also
    TrunkVer build references naturally come from the release workflow.
- **Local TrunkVer tag script plus a tag-triggered GitHub Actions release
  workflow**
  - Pros: one explicit developer command; TrunkVer tags encode the UTC
    timestamp, source commit, and a build reference; the release workflow can
    validate the tag, run tests, build and stamp the plugin, tag the Docker
    image with the release version, and create a GitHub release with the
    plugin attached using the built-in `GITHUB_TOKEN`; no external release
    action is needed because `gh` is preinstalled on GitHub runners.
  - Cons: releases require a developer machine with git credentials and take
    one workflow run; a tag pushed outside the script can trigger the workflow
    and must therefore be validated there.

## Decision

`scripts/release.sh` fetches `main` from the remote (default `origin`),
selects the latest commit on that branch, derives the UTC timestamp
`YYYYMMDDHHMMSS`, takes the short commit SHA, and creates and pushes a
lightweight tag in TrunkVer major format:
`<timestamp>.0.0-g<short-sha>-<build-ref>`, where the build reference defaults
to `local` and can be overridden with `TRUNKVER_BUILD_REF`.

`.github/workflows/release.yml` triggers on pushed tags starting with a digit.
It validates the strict TrunkVer format with `scripts/plugin_release.py`,
verifies that the tagged commit is reachable from `main`, and runs the test
suite. It then stamps the Playnite version (decision 0020), builds the plugin,
packages `extension.yaml`, `Washabi.Playnite.dll`, and `Playnite.SDK.dll` into
`washabi-playnite-plugin-<tag>.zip`, tags the Docker image from decision 0021
with the release tag, and creates a GitHub release named after the tag with
generated notes and the plugin zip attached via `gh release create`. Every
artifact is downloadable from the release page.

`.github/workflows/publish.yml` remains the continuous integration and sync
workflow on `main`; it still publishes `latest` and the commit-SHA image needed
by the release workflow.
