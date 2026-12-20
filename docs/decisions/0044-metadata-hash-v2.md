# 0044 — Metadata hash v2 for extended metadata

## Context

Incremental synchronization detects changed games by comparing a fast
`metadataHash` computed by the Playnite plugin with the hash stored in Washabi
(see
[0033 — Metadata fingerprint for incremental updates](../obsolete/0033-metadata-fingerprint-for-incremental-updates.md)).
The game metadata now includes critic score, date added, store links,
completion status, and categories (see
[0042 — Extended game metadata schema](0042-extended-game-metadata-schema.md)),
so the previous `washabi-metadata-v1` hash no longer represents all required
metadata. Libraries synchronized before this change also lack the new fields.

## Options

- **Keep hash v1 and rely only on `missingMetadata` for the new fields**
  - Pros: no hash version change.
  - Cons: changes to any new metadata field would not trigger an incremental
    update after the first transfer, violating the incremental sync
    requirement.
- **Compare every metadata field over the network**
  - Pros: no hash algorithm duplication.
  - Cons: larger snapshots and slower comparisons for up to 5000 games; goes
    against the fast fingerprint approach already chosen.
- **Bump the versioned hash to `washabi-metadata-v2` including all required
  metadata**
  - Pros: fast single-string comparison still covers every required field;
    legacy v1 hashes differ from v2 hashes and trigger one deterministic
    update; no schema migration script is needed.
  - Cons: plugin and server hash implementations must remain byte-for-byte
    consistent; any future metadata addition needs another version bump.

## Decision

Use `washabi-metadata-v2` as the hash domain separator and append critic score,
canonical added timestamp, normalized store links (`name<TAB>url` lines),
completion status, and normalized categories after the existing fields, keeping
the same length-prefixed UTF-8 field encoding. The Playnite plugin
(`GameMetadata.ComputeMetadataHash`) and server/CLI
(`sync_playnite.metadata_hash`) implement the same canonicalization. Existing
libraries with v1 hashes or without the new fields are reported as changed or
missing and updated once during the next synchronization. This supersedes
[0033 — Metadata fingerprint for incremental updates](../obsolete/0033-metadata-fingerprint-for-incremental-updates.md).
