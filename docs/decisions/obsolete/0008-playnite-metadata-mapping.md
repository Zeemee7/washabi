# 0008 — Playnite metadata mapping and full-replacement sync

> **Obsolete:** Full-replacement synchronization and title-slug-only identity
> were superseded when synchronization became incremental and resumable. See
> [0024 — Incremental, resumable Playnite synchronization (obsolete)](0024-incremental-resumable-playnite-sync.md),
> [0025 — Stable Playnite game identity for incremental sync](../0025-stable-playnite-game-identity.md),
> and
> [0031 — Game metadata schema with release year and source libraries](../obsolete/0031-game-metadata-schema.md).
> The genre mapping and full-replacement sync rules below are no longer
> current; source libraries, release year, metadata hashing, and incremental
> updates replaced them.

## Context

Playnite game records contain many fields (names, HTML descriptions, genre
references, release dates, GUIDs, scores, playtime, ...). washabi's existing
JSON schema and UI expect `id`, `title`, `genre`, `year`, and `description`.
The sync must add games only present in Playnite, remove games missing from
Playnite, and take metadata from Playnite.

## Options

- **Mirror the whole Playnite schema in washabi**
  - Pros: no information loss.
  - Cons: large schema and UI redesign for data the app does not show;
    unnecessary complexity and coupling to Playnite internals.
- **Keep washabi's existing five fields and map Playnite data onto them**
  - Pros: frontend and architecture stay stable; small, transparent mapping;
    existing tests and committed library remain compatible.
  - Cons: Playnite-only fields such as playtime, scores, and tags are not
    displayed.
- **Match games by Playnite GUID versus deriving IDs from titles**
  - GUID pros: stable across title changes. GUID cons: opaque IDs, would
    replace the existing readable IDs (`doom`, `dune-2`, ...), and couples
    washabi identity to Playnite's database internals.
  - Title-slug pros: keeps existing IDs, readable, independent of Playnite
    version/export format. Title-slug cons: renaming a title changes its ID,
    which the CLI reports as a removal plus an addition.

## Decision

Keep washabi's existing game fields and treat the Playnite dataset as the
authoritative source for a full replacement of `data/games.json`:

- `title` comes from `Name` (or `title`/`name`).
- `id` is a lowercase ASCII slug of the title (existing style, e.g. `dune-2`);
  duplicate slugs get `-2`, `-3`, ... suffixes.
- `description` comes from `Description`, with HTML markup stripped, entities
  decoded, and whitespace collapsed to plain text (the UI renders it with
  `textContent`).
- `genre` comes from `Genres`/`Genre` (string, list of names, or list of
  objects with `Name`); multiple genres are joined with `", "` and
  duplicates are removed.
- `year` is the four-digit year extracted from `ReleaseDate` (string or
  `{Year, Month, Day}` object), falling back to `ReleaseYear`.
- Missing optional metadata becomes `""` or `null`; no values are invented,
  and the UI omits absent genre/year/description instead of showing
  placeholders.
- Input is accepted as `{ "games": [...] }` or a bare array with
  case-insensitive field names for compatibility with common JSON exporters.
  Games are sorted case-insensitively by title for deterministic output.
- Invalid or incomplete input (malformed JSON, missing `games`, a game
  without a title) fails with a non-zero exit code and leaves the existing
  library file untouched. Atomic writes via temp file + replace ensure the
  served JSON is never partially written.


> **Update:** The sync is now triggered automatically by Playnite and GitHub
> Actions ([0010](0010-automatic-playnite-sync-via-github.md)), and the schema
> additionally includes `thumbnail` ([0009](0009-thumbnails-as-static-files.md)).

> **Update:** The generated library file and thumbnails are no longer
> committed to the repository; see
> [0017 — Keep game data out of the repository](0017-keep-game-data-out-of-repository.md).

> **Update:** Synchronization is now pushed directly to the washabi server's
> HTTP endpoint ([0022](0022-http-sync-endpoint-in-washabi-server.md)); the
> same Python mapping and atomic replacement logic is used by the server.
