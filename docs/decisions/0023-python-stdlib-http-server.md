# 0023 — Python standard-library HTTP server replacing nginx

## Context

Washabi previously shipped a purely static site in an nginx container. The new
HTTP sync requirement (decision 0022) adds a warm stateful endpoint that must
receive uploads, run the existing Python sync module, serve the updated
library files, and persist them in a writable data directory. The project
targets a single user and avoids unnecessary runtime dependencies.

## Options

- **Keep nginx and add a separate Python backend process in the container**
  - Pros: nginx remains the static file server and reverse proxy.
  - Cons: requires a process supervisor or two containers, internal routing
    configuration, and more moving parts for one user and one API endpoint.
- **Use a Python web framework such as FastAPI/Flask with an ASGI/WSGI server**
  - Pros: framework conveniences, request parsing, and production server
    features.
  - Cons: introduces third-party runtime dependencies and their update cycle
    for a tiny single-user API, and does not reduce the core sync logic.
- **Serve static files and the sync API with Python's standard library**
  - Pros: single process, single container, no third-party runtime
    dependencies, directly imports `scripts/sync_playnite.py`; static serving
    is restricted to the frontend files, `assets/`, and `data/`; simple
    streaming upload handling for zip archives; easy to run locally and test
    with `unittest`.
  - Cons: less featureful than nginx or a production ASGI server; acceptable
    for one user and a read-mostly site, and can be replaced later if load
    grows.

## Decision

Implement `scripts/server.py` using `http.server.ThreadingHTTPServer`. It
serves `index.html`, `styles.css`, `app.js`, `assets/`, and `data/` with
`no-cache` headers and no directory listings, rejects all other static paths,
and handles `GET /api/health` plus the sync API. The `Dockerfile` is based
on `python:3.13-alpine`, runs the server as a non-root user on port 80, and
declares `/app/data` as a volume. `scripts/sync_playnite.py` remains the single
source of truth for metadata mapping, validation, and atomic writes.

> **Update:** The sync routes are now the incremental `GET /api/sync/library`,
> `POST /api/sync/games`, and `POST /api/sync/reconcile` endpoints; see
> [0024 — Incremental, resumable Playnite synchronization (obsolete)](obsolete/0024-incremental-resumable-playnite-sync.md)
> and [0033 — Metadata fingerprint for incremental updates](obsolete/0033-metadata-fingerprint-for-incremental-updates.md).
