# 0042 — Extended game metadata schema

## Context

The requirements extend each game's metadata with critic score, date added,
multiple store links, a single completion status (using Playnite's values), and
multiple categories. All of these must come from the Playnite dataset, be
synchronized incrementally, and be stored without committing library data to
the repository. The previous schema from
[0031 — Game metadata schema with release year and source libraries](../obsolete/0031-game-metadata-schema.md)
covered only title, description, thumbnail, release year, and source libraries.

## Options

- **Store the new metadata in a separate Playnite-specific blob**
  - Pros: minimal change to the existing game object.
  - Cons: frontend filtering would need nested access, schema validation would
    stay weak, and the metadata would not be first-class alongside the existing
    fields.
- **Store new metadata as loosely typed maps/strings**
  - Pros: tolerant of differing Playnite export shapes.
  - Cons: ambiguous comparisons and filtering, brittle metadata hash, and poor
    discoverability for the frontend.
- **Add explicit, normalized fields to the existing game object**
  - Pros: the stored schema mirrors the requirement vocabulary; filters and
    sorting can use stable typed values; normalization keeps duplicate copies
    and repeated metadata deterministic.
  - Cons: legacy entries lack the new fields and must be reported as missing
    metadata and re-transferred once.

## Decision

Extend the stored game schema with:

- `criticScore` — integer from 0 to 100, or `null` when absent/invalid; mapped
  from Playnite `CriticScore`.
- `added` — canonical UTC timestamp `YYYY-MM-DDTHH:MM:SSZ`, or `null` when
  absent; mapped from Playnite `Added` (timezone offsets are converted to UTC).
- `storeLinks` — list of `{ "name", "url" }` objects, trimmed, deduplicated
  case-insensitively, and sorted by name then URL; mapped from Playnite `Links`
  (or lowercase/alias export keys).
- `completionStatus` — normalized plain-text string or `null`; mapped from
  Playnite `CompletionStatus.Name` (the Playnite status values, e.g. Played,
  Beaten, Completed, Playing, Abandoned, On Hold, Plan to Play).
- `categories` — list of normalized category names, trimmed, deduplicated
  case-insensitively, and sorted; mapped from Playnite `Categories`.

The Playnite plugin exports matching fields (`CriticScore`, `Added`,
`StoreLinks`, `CompletionStatus`, `Categories`) and the HTTP sync/CLI server
normalizes the same way for JSON exports. Existing entries without these
fields are detected as missing required metadata and updated by the next sync.
This supersedes
[0031 — Game metadata schema with release year and source libraries](../obsolete/0031-game-metadata-schema.md).
