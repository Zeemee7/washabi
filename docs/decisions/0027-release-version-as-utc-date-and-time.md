# 0027 — Release version as UTC date and time

## Context

The requirements now define the release version with the
`Major.Minor.Build.Revision` scheme directly: the UTC date `YYYYMMDD` is the
major component, the UTC time `HHMMSS` is the minor component, and build and
revision are `0`, for example `20261218.230055.0.0` for 2026-12-18 23:00:55
UTC. This replaces the single 14-digit timestamp component
(`20261218230055.0.0`) and the mapping to a separate Playnite manifest version
from decision [0026](obsolete/0026-release-versions-without-source-or-build-references.md).

## Options

- **Keep `<timestamp>.0.0` tags and derive `YYYYMMDD.HHMMSS.0.0` only for Playnite**
  - Pros: no change to existing tags and script.
  - Cons: contradicts the requirement that the release version itself uses the
    four-part `Major.Minor.Build.Revision` scheme; the tag and extension version
    would differ.
- **Use `YYYYMMDD.HHMMSS.0.0` for the release tag, Docker image, and Playnite
  extension version**
  - Pros: one release version across all artifacts, matches the requirement
    literally, every component is valid in a .NET/Playnite version, sortable
    by date and time, and requires no transformation step.
  - Cons: tags are longer and differ from previously published tags; the tag
    no longer has a single timestamp component.

## Decision

`scripts/release.sh` derives the version from the current UTC date and time as
`YYYYMMDD.HHMMSS.0.0` and tags the latest commit on `main` with it. The tag is
used unchanged as the GitHub release name, Docker image tag, Playnite plugin
zip filename, assembly informational version, and stamped `extension.yaml`
version. `scripts/plugin_release.py` validates the
`YYYYMMDD.HHMMSS.0.0` format (including a valid calendar date and time) and
writes the same value into the Playnite manifest.

> **Update:** The same release version is also stamped into the Playnite DLL's
> file version and informational version during the release build; see
> [0030 — Release version in the Playnite DLL file version](0030-playnite-dll-file-version.md).
