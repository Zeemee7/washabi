# 0024 — Incremental, resumable Playnite synchronization (obsolete)

> **Obsolete:** Superseded by
> [0033 — Metadata fingerprint for incremental updates](../obsolete/0033-metadata-fingerprint-for-incremental-updates.md)
> and
> [0032 — Use DuplicateHider results for duplicates and hidden games](../0032-duplicatehider-source-merging.md).
> The requirements now update existing games when metadata is missing or
> changed (not only add missing games), consider DuplicateHider duplicates and
> hidden games, and include source libraries in the snapshot. The resumable
> batch/checkpoint principle remains in the replacement decisions.

## Context

The requirements now state that synchronization is incremental: only games
that are not part of Washabi's game library are transferred from Playnite to
Washabi. If a synchronization is cancelled, games that were already
transferred must not have to be transferred again later. Previously the
Playnite plugin built one zip with the entire library and posted it to
`POST /api/sync`, where the server replaced `games.json` and the whole
`thumbnails/` directory atomically. That required re-uploading every game and
thumbnail on every sync and lost all progress if the upload was interrupted.

## Options

- **Keep single-request full replacement**
  - Pros: simple client and server; one atomic swap.
  - Cons: violates the incremental requirement (all games and thumbnails are
    re-transferred on every run) and loses all progress on cancellation.
- **Plugin still sends the full export; the server ignores games it already has**
  - Pros: minimal protocol change; resumable after a completed request.
  - Cons: still transfers all games from Playnite to Washabi over HTTP, which
    directly contradicts "only games that are not part of Washabi's game
    library are transferred"; a cancelled upload still wastes the transfer.
- **Plugin fetches library identities, uploads missing games in persisted
  batches, then reconciles removals**
  - Pros: only missing games and their thumbnails cross the network; each
    completed batch is persisted immediately, so a cancelled or failed sync
    resumes from the next sync without re-uploading completed games; server
    writes stay small and idempotent; works over the existing HTTP plus shared
    Bearer token setup.
  - Cons: several round trips and a three-endpoint protocol instead of one;
    the library is briefly in a partially-synced state between a cancelled
    upload and the next successful sync.
- **One long streaming upload persisted per game**
  - Pros: single connection; per-game checkpoints possible.
  - Cons: custom streaming framing or chunked resume handling, more complex
    error recovery, and partial request parsing in the standard-library
    server.

## Decision

Use a client-driven incremental protocol with small persisted batches:

1. `GET /api/sync/library` (Bearer token) returns the current library
   identities (`id`, `title`, `playniteId`).
2. The Playnite plugin compares them with its games (see
   [0025 — Stable Playnite game identity](0025-stable-playnite-game-identity.md))
   and uploads only missing games in batches of 25 via
   `POST /api/sync/games`. The endpoint accepts the existing JSON, multipart,
   and zip formats, validates the whole batch, adds only games whose identity
   is not already present (existing games are left untouched), copies only
   the new thumbnails, and atomically updates `games.json` before responding.
3. Only after all missing games were accepted, the plugin sends all current
   Playnite game identities to `POST /api/sync/reconcile`. The server removes
   games absent from that list and prunes unreferenced thumbnails.

If a sync is cancelled or fails during the upload phase, completed batches
remain in the library; the next sync skips them because they appear in
`GET /api/sync/library`, and reconciliation runs only after all missing games
are present. Batch add responses report `added`, `skipped`, and `total`;
reconcile responses report `removed` and `total`. As required by "only games
that are not part of Washabi's game library are transferred", existing games
are not updated by the sync. The offline CLI `scripts/sync_playnite.py` uses
the same incremental semantics locally (add missing, keep existing unchanged,
remove absent, prune stale thumbnails). All sync endpoints keep the existing
`WASHABI_SYNC_TOKEN` Bearer authentication and 503 behavior when the token is
not configured.
