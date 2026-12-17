# 0003 — No authentication for a single user

## Context

The requirements state that there is exactly one user and that this user can
view the game library without authentication. The application exposes only
read-only data.

## Options

- **Authentication (password, SSO, sessions)**
  - Pros: protects the library if deployed publicly.
  - Cons: contradicts the stated requirement, adds secrets management, login UI,
    session handling, and server logic that the project does not need.
- **No authentication**
  - Pros: simplest possible experience and implementation; the user opens the
    page and sees their library. Matches the requirement directly.
  - Cons: anyone with network access can view the library. Acceptable because
    the data is non-sensitive and read-only, and deployment is expected to be
    local/private.

## Decision

Do not implement authentication. All resources are served publicly. If the
project ever handles sensitive data or becomes write-capable, authentication
should be reconsidered and added at that time (a static app could then be
fronted by a reverse proxy or backed by an authenticated API).


> **Update:** The library is now intentionally publicly accessible at
> `games.simon-erhardt.de`. No authentication remains valid because the data is
> read-only and non-sensitive (see [0011](0011-hosting-on-games-subdomain-behind-traefik.md)).
