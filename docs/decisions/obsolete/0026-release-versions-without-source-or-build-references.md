> **Obsolete:** The release version scheme was superseded by
> [0027 — Release version as UTC date and time](../0027-release-version-as-utc-date-and-time.md).
> Requirements now define the release version directly as
> `YYYYMMDD.HHMMSS.0.0` instead of a single timestamp component.

# 0026 — Release versions without source or build references

## Context

The requirements now define the release version as a TrunkVer-based version
without the source and build references: instead of
`20261218230055.0.0-g9fbefd7-local`, the release version is
`20261218230055.0.0`. If a step requires a `Major.Minor.Build.Revision`
scheme, a `.0` revision is appended. The release script tags the latest commit
on `main` with this version, and pushing the tag triggers a GitHub release
with all artifacts (the Playnite extension zip and the Docker image tagged
with the release version). This supersedes the full TrunkVer tag format of
decision [0019](../obsolete/0019-trunkver-release-tags-and-automated-github-releases.md)
and the previous Playnite version mapping of decision
[0020](../obsolete/0020-playnite-plugin-version-mapping.md).

## Options

- **Keep full TrunkVer tags with source and build references**
  - Pros: existing script and workflow unchanged; tags identify the source
    commit and build environment.
  - Cons: directly contradicts the new requirement to omit both references.
- **Use `<timestamp>.0.0` as the release version and tag**
  - Pros: matches the required scheme, works as a Git tag, GitHub release
    name, and Docker tag; simple deterministic script; no build or source
    context needed.
  - Cons: tags no longer encode the commit SHA, so the tag must be verified
    against `main` in the release workflow (already done).
- **For the Playnite extension version, use `<timestamp>.0.0.0` directly**
  - Pros: literal application of appending a `.0` revision.
  - Cons: invalid for Playnite because `System.Version.TryParse` limits every
    component to a 32-bit signed integer and the 14-digit timestamp overflows
    it, so Playnite rejects the extension.
- **For the Playnite extension version, split the timestamp and append the
  `.0` revision: `YYYYMMDD.HHMMSS.0.0`**
  - Pros: valid .NET version accepted by Playnite, deterministic and sortable,
    preserves the full timestamp, follows the `Major.Minor.Build.Revision`
    scheme with the required `.0` revision, and updates cleanly from the
    previous `YYYY.MM.DD.HHMMSS` versions.
  - Cons: the first two components split the release timestamp into date and
    time rather than using the timestamp literally as one component.

## Decision

`scripts/release.sh` fetches the latest commit on `main`, derives the UTC
timestamp `YYYYMMDDHHMMSS`, and creates and pushes the tag
`<timestamp>.0.0` (for example `20261218230055.0.0`) on that commit.

`scripts/plugin_release.py` validates release versions against
`^[1-9][0-9]{13}\.0\.0$`. The release workflow keeps triggering on pushed tags
starting with a digit; it verifies the tag is a valid release version, that
its commit is on `main`, builds and packages the Playnite plugin, retags the
commit-SHA Docker image as `ghcr.io/zeemee7/washabi:<release version>`, and
creates the GitHub release with the plugin zip attached. The plugin zip
filename and assembly informational version use the full release version.

For the Playnite manifest, `20261218230055.0.0` becomes
`20261218.230055.0.0`: the timestamp is split into `YYYYMMDD` and `HHMMSS` so
each component fits in a 32-bit signed integer, and the build and revision
components are `.0` as required by the four-part scheme.
