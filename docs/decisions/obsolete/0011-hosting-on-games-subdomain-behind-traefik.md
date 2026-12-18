> **Obsolete:** Superseded by
> [0012 — Publish a Docker image to GitHub Container Registry](../0012-publish-docker-image-to-github.md).
> The requirements now state that integration into and deployment to
> `simon-erhardt.de` are not part of this project, and that any server part is
> deployed as a Docker image to GitHub. Publishing the nginx image to GHCR and
> leaving hosting integration to `simon-erhardt.de` replaces the SSH/rsync
> deployment and server-side compose file described below.

# 0011 — Hosting on games.simon-erhardt.de behind the existing Traefik

## Context

The requirements now state that the library is accessible from the internet as
part of `simon-erhardt.de`, using the subdomain `games.simon-erhardt.de`. The
`simon-erhardt.de` repository already operates a Hetzner server with Docker
Compose, Traefik as reverse proxy/TLS terminator on the shared
`apps_default` network, and GitHub Actions deployments over SSH using a
dedicated deploy user key. washabi remains a zero-build static site.

## Options

- **GitHub Pages with a custom domain**
  - Pros: no server operations; built-in HTTPS; simple deployment workflow.
  - Cons: introduces a second hosting platform outside the existing
    `simon-erhardt.de` infrastructure and DNS/TLS management; diverges from
    how the other subdomains are operated.
- **Build a new dedicated server or backend**
  - Pros: complete control.
  - Cons: unnecessary cost and operational overhead for static files.
- **Static nginx container behind the existing Traefik**
  - Pros: reuses existing Traefik routing and Let's Encrypt certificates,
    matches the `noah-erhardt.de` static-container pattern, no build step or
    backend, and keeps DNS pointed at the existing server.
  - Cons: depends on the server layout and deploy credentials; the container
    definition must stay compatible with the existing `apps_default` network
    and Traefik label conventions.

## Decision

Deploy the static site as a small `nginx:alpine` container (`deploy/docker-compose.yml`)
that bind-mounts the synced files from `/opt/simon-erhardt.de/data/washabi/site`
and joins the external `apps_default` Docker network. Traefik routes
`Host(games.simon-erhardt.de)` to it with the existing `http-resolver` TLS
resolver. The repository's GitHub Actions workflow deploys on every push to
`main` (after running the Playnite sync when `import/` exists and running the
tests) by rsyncing the static files and compose file over SSH and recreating
the container.

Prerequisites, documented in the README: a DNS record pointing
`games.simon-erhardt.de` at the existing server, and the
`DEPLOY_USER_PRIVATE_KEY` repository secret (optionally `DEPLOY_HOST` /
`DEPLOY_USER` repository variables). The app remains publicly readable without
authentication because the data is non-sensitive and read-only.
