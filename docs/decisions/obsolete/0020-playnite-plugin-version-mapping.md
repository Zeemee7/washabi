> **Obsolete:** The tag format and Playnite version mapping were superseded by
> [0026 — Release versions without source or build references](../0026-release-versions-without-source-or-build-references.md).
> Release tags no longer contain source or build references, and the Playnite
> manifest version now appends a `.0` revision as required.

# 0020 — Map the TrunkVer release tag to a numeric Playnite plugin version

## Context

The requirements state that the Playnite extension is a release artifact whose
version corresponds to the release version (the TrunkVer tag), while the
Playnite extension manifest requires a version that Playnite accepts. Playnite
validates `extension.yaml`'s `Version` field with `System.Version.TryParse`,
which accepts only two to four numeric components. A raw TrunkVer such as
`20261218225400.0.0-gabc1234-local` is not accepted by Playnite.

## Options

- **Write the raw TrunkVer tag into `extension.yaml`**
  - Pros: exact textual match with the release tag.
  - Cons: Playnite rejects the extension with "Extension version string must
    be a real version!" because of the `.0.0-...` suffix.
- **Use a manually incremented numeric version or a CI run number**
  - Pros: simple valid .NET version.
  - Cons: does not correspond to the TrunkVer release tag, can drift or reset,
    and reintroduces the manual versioning ceremony TrunkVer avoids.
- **Derive a numeric .NET version deterministically from the TrunkVer
  timestamp**
  - Pros: valid for Playnite, deterministic from the release tag, sortable in
    release order, no additional state; the full TrunkVer remains available in
    the assembly informational version.
  - Cons: the numeric manifest version omits the source and build references,
    so it is not globally unique if two releases happened in the same second
    (which TrunkVer itself also discourages).

## Decision

`scripts/plugin_release.py` validates the TrunkVer tag and maps its
`YYYYMMDDHHMMSS` UTC timestamp to `YYYY.MM.DD.HHMMSS`, e.g.
`20261218225400.0.0-gabc1234-local` becomes `2026.12.18.225400`. Every
component fits in a 32-bit signed integer, so Playnite's
`System.Version.TryParse` accepts it. During the release workflow the script
stamps this value into `playnite/extension.yaml` before building, and the
build sets `InformationalVersion` to the full TrunkVer tag. The committed
`extension.yaml` keeps a valid placeholder version; only release artifacts
carry the release version.
