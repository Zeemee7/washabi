# 0012 — Publish a Docker image to GitHub Container Registry

## Context

The requirements now state that integration into and deployment to
`simon-erhardt.de` are not part of this project, and that if the project
consists of a server part, it is deployed as a Docker image to GitHub.
Previously the repository deployed directly to the `simon-erhardt.de` server
over SSH and shipped a server-specific `deploy/docker-compose.yml` with
Traefik labels and a bind-mounted host directory (obsolete decision 0011).
The web app itself remains a static site with no application backend.

## Options

- **Deploy over SSH to the existing server (previous approach)**
  - Pros: direct control over the running container; no registry involved.
  - Cons: couples the repository to server paths, Traefik, and deploy
    credentials, and violates the new requirement that integration and
    deployment to `simon-erhardt.de` are out of scope.
- **Serve only static files and skip containerization**
  - Pros: smallest possible artifact; no Docker dependency.
  - Cons: does not provide the Docker image required for any server part, so
    `simon-erhardt.de` would have to package the files itself.
- **Build an nginx image in this repository and publish it to GitHub
  Container Registry (GHCR)**
  - Pros: self-contained artifact, standard GitHub registry using the
    workflow's built-in token without extra secrets, immutable version tags,
    and the external host can consume the image without access to this
    repository's deployment internals.
  - Cons: introduces a Dockerfile and image build to maintain, and the image
    must be publicly pullable (or the consumer authenticated) for external
    deployment.

## Decision

Add a root `Dockerfile` based on `nginx:1.31.8-alpine` that copies
`index.html`, `styles.css`, `app.js`, `assets/`, and `data/` into
`/usr/share/nginx/html` and exposes port 80. A root `.dockerignore` keeps
unrelated repository files out of the build context.

The GitHub Actions workflow (`.github/workflows/publish.yml`) continues to
synchronize Playnite imports and run the tests on every push to `main` and on
manual dispatch, then builds the image and publishes it to
`ghcr.io/zeemee7/washabi` with the tags `latest` and the commit SHA. It uses
`GITHUB_TOKEN` with `contents: write` and `packages: write` permissions, so no
SSH deploy key or other secret is required.

The server-specific `deploy/` compose file and SSH/rsync deployment steps are
removed. How the image is pulled, routed, and served as
`games.simon-erhardt.de` (including DNS, TLS, and Traefik configuration) is
owned by the external `simon-erhardt.de` integration and is not part of this
repository.

> **Update:** The image now runs `scripts/server.py` on `python:3.13-alpine`
> instead of nginx, so the same container serves the frontend and the HTTP sync
> API and stores game data in `/app/data`; see
> [0023 — Python standard-library HTTP server replacing nginx](0023-python-stdlib-http-server.md)
> and [0022 — HTTP sync endpoint in the washabi server](0022-http-sync-endpoint-in-washabi-server.md).
