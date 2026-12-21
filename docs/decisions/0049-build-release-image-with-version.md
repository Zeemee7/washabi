# 0049 — Build the release Docker image with the release version baked in

## Context

The requirements now state that Washabi's release version must be shown to
users. The frontend is served by the Washabi server, so the server inside the
release Docker image has to know which release it belongs to. Previously the
release workflow only retagged the commit-SHA image built by the `Publish`
workflow ([0021](obsolete/0021-docker-release-image-retagged-from-main-build.md)).
That image was built from a `main` push and therefore cannot contain the
release version, which is only assigned later when the tag is created.

## Options

- **Keep retagging the commit-SHA image and pass the version at runtime**
  - Pros: no additional image build; reuses the exact image digest published
    from `main`.
  - Cons: every deployment (including the external `simon-erhardt.de`
    integration) would have to configure the version environment variable;
    the displayed version could silently drift from the image tag.
- **Read the version from the GitHub release or repository at runtime**
  - Pros: no build change.
  - Cons: adds a network dependency to every page load, can fail or be rate
    limited, leaks release infrastructure into the runtime, and makes local
    development differ from production.
- **Build the release Docker image in the release workflow with the release
  version as a build argument**
  - Pros: the image knows its exact version automatically, the value is
    guaranteed to match the image tag, no runtime configuration is required,
    and generated game data remains outside the image in the `/app/data`
    volume.
  - Cons: the release workflow builds the image separately from the
    `Publish` workflow instead of retagging the same digest; release runs take
    slightly longer.

## Decision

The `Dockerfile` accepts a `WASHABI_VERSION` build argument (default `dev`) and
exposes it to the server as the `WASHABI_VERSION` environment variable. The
release workflow (`.github/workflows/release.yml`) builds and pushes
`ghcr.io/zeemee7/washabi:<release-version>` with
`WASHABI_VERSION=<release-version>`. The `Publish` workflow continues to build
and publish the `latest` and commit-SHA images with the `dev` default.
