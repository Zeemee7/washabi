> **Obsolete:** Superseded by [0044 — Metadata hash v2 for extended metadata](../0044-metadata-hash-v2.md). The versioned fingerprint now includes the extended game metadata as `washabi-metadata-v2`.

# 0033 — Metadata fingerprint for incremental updates

## Context

Synchronization must be incremental and transfer a game only when it is new
to Washabi, when Washabi lacks required metadata, or when the required
metadata changed in Playnite. Comparing all metadata field by field over the
network or re-uploading everything on each run does not meet the requirement
that change detection is very fast. Existing games must now be updatable, not
left untouched.

## Options

- **Transfer all games every time and let the server diff**
  - Pros: simplest client.
  - Cons: violates incremental transfer requirement and wastes bandwidth on
    large libraries.
- **Return full metadata for every Washabi game in the snapshot**
  - Pros: server-side comparison; no hash algorithm in the client.
  - Cons: larger payloads, still needs comparison logic, and thumbnail change
    detection is not represented by stored path alone.
- **Versioned metadata fingerprint stored per game and returned in the
  snapshot**
  - Pros: snapshot stays small and fast; the plugin computes one local hash
    per game and compares strings; covers title, description, release year,
    source libraries, and thumbnail changes; legacy entries without a
    fingerprint are detected as missing metadata and updated once.
  - Cons: the hash/canonicalization must stay consistent between plugin and
    server; changing required metadata requires bumping the hash version.

## Decision

Each game stores a `metadataHash`: SHA-256 over a length-prefixed, versioned
UTF-8 encoding of the canonical required metadata (plain-text title,
plain-text description, release year, sorted unique source libraries, and a
thumbnail fingerprint). The Playnite plugin computes the hash for each
canonical game using the same algorithm; the thumbnail fingerprint is a fast
file-length/modification-time fingerprint for local covers or `url:<url>` /
`missing` for remote/absent covers, so checking thousands of games stays
fast. The plugin exports `MetadataHash` with each transferred game; the
server validates and stores a supplied 64-character lowercase hex hash (so
the next comparison is stable) and otherwise computes the hash itself for
CLI/JSON exports. Remote thumbnail content is fingerprinted by its URL;
server-side CLI ingestion fingerprints local thumbnail content by SHA-256.

`GET /api/sync/library` returns `id`, `title`, `playniteId`, `metadataHash`,
and `missingMetadata` per game. The plugin uploads a canonical game when no
Washabi match exists, when `missingMetadata` is true, when the hash is absent
or differs, or when the legacy entry lacks a Playnite ID. Existing games
matched by Playnite GUID (or title fallback) are updated in place while
keeping their readable `id`; `POST /api/sync/games` returns `added`,
`updated`, `skipped`, and `total`. Uploaded batches are still persisted
immediately, so a cancelled sync resumes without re-transferring accepted
games. The same add/update/reconcile semantics are implemented by
`scripts/sync_playnite.py`.
