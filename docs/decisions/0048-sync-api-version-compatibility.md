# 0048 — Sync API version compatibility check

## Context

The requirements now state that the Playnite plugin must automatically detect
whether the remote Washabi server and the plugin are compatible, and prevent
synchronization when they are not. The server and plugin are released from the
same repository with the same release version, but a server deployment can
lag behind a newly installed plugin (or the plugin can be outdated relative to
a redeployed server). Incompatible clients could otherwise partially write or
reconcile a library with a payload format the other side does not understand.

## Options

- **Compare the release version strings exactly**
  - Pros: no extra protocol field; the same release version is already
    stamped into the Docker image tag and the plugin manifest/DLL.
  - Cons: couples wire compatibility to release cadence (every server
    redeploy would require an immediate plugin update and vice versa); local
    development builds have no release version; unrelated bug-fix releases
    would block sync.
- **Rely on request validation errors and let sync fail**
  - Pros: no new API surface.
  - Cons: an incompatible client could upload some batches before hitting a
    rejected request, leaving the library partially modified; the failure
    would not explain that the versions are incompatible.
- **Use an explicit sync API version advertised by the server and sent by the
  plugin**
  - Pros: expresses wire compatibility independently of release versions;
    decoupled deployment and plugin update cadence; easy to test and bump
    when the sync contract changes; checked before any write, and enforced on
    writes for defense in depth.
  - Cons: maintains one integer constant in both the Python server and the C#
    plugin, which must be bumped together when the sync contract changes (a
    test guards against drift).

## Decision

Introduce an integer sync API version (`1`) in both
`scripts/server.py` (`SYNC_API_VERSION`) and `playnite/WashabiClient.cs`
(`SyncApiVersion`), using the `X-Washabi-Sync-Api-Version` header.

The server advertises the version in the `syncApiVersion` field of
`GET /api/health` and `GET /api/sync/library` and in the
`X-Washabi-Sync-Api-Version` response header on all JSON responses. After
fetching the library snapshot, the plugin compares the returned
`syncApiVersion` with its expected version **before** preparing or uploading
any game and before reconciliation. On a mismatch (or a missing field from an
older server), sync is aborted without any write, no progress is shown, and
the plugin logs the error and raises the standard Playnite error notification
explaining which server/plugin sync API versions differ. No dialogs are
shown.

The plugin sends the header on every request. The server rejects
`POST /api/sync/games` and `POST /api/sync/reconcile` requests with a missing
or mismatched header with HTTP 426 Upgrade Required and a JSON body containing
the expected `syncApiVersion`, leaving the stored library untouched. Read-only
`GET /api/sync/library` remains callable without the header so the handshake
is always possible. Authentication is still checked first, preserving 401/503
responses for unauthenticated or unconfigured servers.

When a future change makes old and new sync payloads or semantics
incompatible, both constants must be incremented together; the test suite
asserts that the server and plugin constants and header name match.
