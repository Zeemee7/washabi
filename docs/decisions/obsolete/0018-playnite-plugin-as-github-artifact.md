> **Obsolete:** Superseded by
> [0019 — TrunkVer release tags and automated GitHub releases](../0019-trunkver-release-tags-and-automated-github-releases.md).
> The requirements now define versioned releases: the Playnite extension is a
> downloadable asset of a TrunkVer-tagged GitHub release whose version matches
> the release version, replacing the ephemeral GitHub Actions artifact.

# 0018 — Provide the Playnite plugin as a GitHub Actions artifact

## Context

The requirements now state that any Playnite extensions are provided as project
artifacts in GitHub. The repository contains a C# `GenericPlugin`
(`playnite/Washabi.Playnite.csproj`) that GitHub Actions already builds with the
.NET SDK as part of the `Sync and Publish` workflow. Previously the compiled
plugin was only produced transiently in the workspace and was not available to
download from GitHub, so users had to build it locally.

## Options

- **Upload the built plugin as a GitHub Actions workflow artifact**
  - Pros: uses the standard GitHub artifact mechanism with the built-in
    `GITHUB_TOKEN`; no release process or versioning policy is required; the
    artifact is produced and refreshed on every push to `main` and manual
    dispatch alongside the Docker image; users can download a zip directly
    from the workflow run.
  - Cons: artifacts expire after GitHub's retention period (90 days by
    default), so an older run is needed if the latest artifact has expired.
- **Attach the plugin to GitHub Releases**
  - Pros: persistent, versioned downloads with release notes.
  - Cons: requires introducing tags, a release cadence, and release automation
    not otherwise needed by the project; the plugin version is managed in
    `extension.yaml` and does not currently have a release workflow.
- **Commit the built DLL and manifest to the repository**
  - Pros: available immediately after checkout without a workflow run.
  - Cons: binaries in version control bloat the repository, go stale compared
    to the source, and duplicate the build already performed in CI.

## Decision

The `Sync and Publish` workflow uploads the built Playnite plugin files
(`extension.yaml`, `Washabi.Playnite.dll`, and `Playnite.SDK.dll`) from
`playnite/bin/Release/net462/` as the GitHub Actions artifact
`washabi-playnite-plugin` using `actions/upload-artifact` with
`if-no-files-found: error`. The .NET build remains the single source of the
artifact. `tests/test_plugin.py` verifies that the workflow uploads the
artifact and includes the required files.
