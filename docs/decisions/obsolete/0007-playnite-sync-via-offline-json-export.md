> **Obsolete:** Superseded by
> [0010 — Automatic Playnite sync via GitHub commits](../0010-automatic-playnite-sync-via-github.md).
> The requirements now demand automatic synchronization from Playnite without
> user interaction. The offline JSON export and Python sync CLI still exist as
> the internal data transformation and manual fallback, but they are no longer
> the primary user workflow.

# 0007 — Playnite sync via offline JSON export

## Context

The requirements now state that the user's Playnite game library is
synchronized with washabi: games are added when present in Playnite, removed
when no longer in Playnite, and washabi metadata comes from Playnite.
washabi is a static, read-only web app for a single user; Playnite is a
Windows desktop application whose library is stored in binary LiteDB files
(`library/games.db`, plus separate `genres.db` etc. referenced by GUID).

## Options

- **Read Playnite's LiteDB database directly from Python**
  - Pros: no export step; reads the source of truth directly.
  - Cons: LiteDB is a C#-specific binary format with no Python standard-library
    reader, the schema has changed across Playnite major versions, and the
    database may be locked while Playnite runs. Would require a third-party
    dependency and brittle reverse engineering.
- **Live integration with a Playnite REST API plugin (e.g. playnite-bridge or
  Playnite Web)**
  - Pros: automatic/real-time sync without manual export.
  - Cons: requires installing and running a third-party plugin/server on the
    Playnite machine, token management, network access, and a sync process
    that stays alive. Contradicts the project's intentionally static,
    dependency-free architecture for an infrequent single-user sync.
- **Offline CLI sync consuming a Playnite JSON export**
  - Pros: keeps the web app purely static; uses only the Python standard
    library; the mapping and sync logic are easy to test; works with a plain
    JSON export produced by the included small Playnite exporter extension.
    A full run reads the export, computes the resulting library in memory,
    and atomically replaces `data/games.json`, so malformed input never
    corrupts the existing library.
  - Cons: the user must export from Playnite and run the sync command
    manually. Acceptable for a single user whose library changes rarely.

## Decision

Implement synchronization as an offline command-line tool,
`scripts/sync_playnite.py`, that takes a Playnite JSON export and updates
`data/games.json` in one atomic full-replacement sync. Include a minimal
Playnite script extension (`playnite/extension.yaml` and
`playnite/ExportWashabi.psm1`) that exports the current library in the
expected JSON format from Playnite's Extensions menu (`Export library for
washabi`). No backend or runtime dependency is added to the web app.
