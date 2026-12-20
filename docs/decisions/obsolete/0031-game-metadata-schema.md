> **Obsolete:** Superseded by [0042 — Extended game metadata schema](../0042-extended-game-metadata-schema.md). The metadata schema now also includes critic score, date added, store links, completion status, and categories.

# 0031 — Game metadata schema with release year and source libraries

## Context

The requirements define a game's metadata as title, description, thumbnail,
release year, and one or more source libraries (for example Steam, GOG, Epic)
because a game may have been bought multiple times. The implementation
previously stored title, description, thumbnail, year, and an additional
genre field that is not part of the requirements.

## Options

- **Keep the existing schema and add `sources`**
  - Pros: minimal migration; no change to existing consumers.
  - Cons: keeps an unrequired `genre` field that has to be fetched, stored,
    and rendered without being required; ambiguous naming for sources.
- **Store only the required metadata plus sync bookkeeping**
  - Pros: data model matches the requirements exactly; smaller payloads and
    simpler UI; release year is a first-class required field.
  - Cons: existing stored games lack `sourceLibraries` and `metadataHash`, so
    they are transferred/updated once on the next sync (handled as missing
    metadata).

## Decision

Store each game as:

- `id` — stable readable title slug,
- `title`,
- `description` (plain text, may be empty),
- `year` (integer release year or `null`),
- `sourceLibraries` (sorted, case-insensitive unique list of source names),
- `thumbnail` (local/remote path or placeholder),
- `playniteId` (canonical Playnite GUID or `null`),
- `metadataHash` (see
  [0033 — Metadata fingerprint for incremental updates](../obsolete/0033-metadata-fingerprint-for-incremental-updates.md)).

The `genre` field is removed from the export, stored schema, and frontend
cards. The frontend displays the release year and source libraries as compact
metadata on each card. Legacy stored games without the new fields are treated
as missing required metadata and updated by the next synchronization.
