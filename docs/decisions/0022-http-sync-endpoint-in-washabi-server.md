# 0022 — HTTP sync endpoint in the Washabi server

## Context

The requirements now state that synchronization must be possible via HTTP,
regardless of where the game library runs (for example locally or on
`simon-erhardt.de`). Previously the Playnite plugin committed an import bundle
to GitHub through the GitHub API, and GitHub Actions rebuilt the Docker image
with the generated library data inside it (decision 0010). That flow required a
GitHub token, a successful CI run, a new image build, and a redeployment of the
container before updated games became visible; it also could not update a
locally running Washabi instance.

## Options

- **Keep the GitHub commit flow**
  - Pros: no server-side write path; historical audit trail in Git; no runtime
    volume.
  - Cons: requires GitHub credentials in Playnite; updates only reach a
    running instance after CI builds and the deployment pulls a new image;
    cannot sync directly to a local server; couples every sync to GitHub.
- **Add a sync API to the external `simon-erhardt.de` server**
  - Pros: works remotely.
  - Cons: puts Washabi-specific logic and storage into another project,
    contradicts the deployment boundary, and still leaves local instances
    without sync.
- **Expose an authenticated HTTP sync endpoint in the Washabi server itself**
  - Pros: the Playnite plugin only needs a configurable server URL and shared
    token; works identically against `http://localhost:8000` and
    `https://games.simon-erhardt.de`; receives data directly and writes it
    atomically; reuses the existing Python sync logic and validation; no
    GitHub credential or Actions rebuild needed for game updates.
  - Cons: introduces a stateful, writable server component and a persistent
    data volume; requires protecting the write endpoint with a shared secret.

## Decision

The Washabi server exposes `POST /api/sync` (plus `GET /api/health`). The
endpoint accepts a Playnite export as `application/json`,
`multipart/form-data` (`export` JSON part plus thumbnail files), or an
`application/zip` archive containing `playnite-export.json` and optional
`thumbnails/`. All forms are validated and processed by the existing
`scripts/sync_playnite.py` mapping and atomic replacement logic.

The Playnite plugin builds a zip archive of its export bundle and posts it to
`<serverUrl>/api/sync` with an `Authorization: Bearer <syncToken>` header.
Configuration is a `config.json` in the plugin user data directory with
`serverUrl` (default `https://games.simon-erhardt.de`) and `syncToken`.
The GitHub commit flow, import bundle workflow, and GitHub client in the
plugin are removed.

The server reads the shared token from `WASHABI_SYNC_TOKEN`. If it is unset,
the sync endpoint is disabled (HTTP 503); requests with a missing or wrong
token receive HTTP 401. Token comparison uses a constant-time comparison.
Viewing the library remains unauthenticated, as required.

Synced data is stored in `data/games.json` and `data/thumbnails/` inside the
container's `/app/data` directory. The Docker image declares that directory as
a volume so a deployment can mount persistent storage and keep the library
across container replacements.

> **Update:** The single full-export `POST /api/sync` endpoint was replaced by
> the incremental, resumable API (`GET /api/sync/library`,
> `POST /api/sync/games`, `POST /api/sync/reconcile`); see
> [0024 — Incremental, resumable Playnite synchronization (obsolete)](obsolete/0024-incremental-resumable-playnite-sync.md)
> and [0033 — Metadata fingerprint for incremental updates](obsolete/0033-metadata-fingerprint-for-incremental-updates.md).
> The HTTP sync endpoint, shared token protection, and persistent data volume
> decisions above remain in effect.
>
> **Update:** The same `serverUrl` and `syncToken` settings are now edited in
> Playnite's plugin settings UI; see
> [0028 — Configure the Playnite plugin in Playnite's settings UI](0028-playnite-plugin-settings-in-playnite-ui.md).
