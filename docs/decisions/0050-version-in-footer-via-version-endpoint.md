# 0050 — Show the release version subtly in the footer via an API endpoint

## Context

The requirements state that Washabi's release version is shown as subtle
information. The version is baked into the server at image build time
([0049](0049-build-release-image-with-version.md)), while the frontend is a
static single-page app without a build step. The information must not compete
with the game library content on either desktop or mobile.

## Options

- **Generate a version-specific HTML or JSON file during the Docker build**
  - Pros: no server API needed.
  - Cons: mutates static frontend assets during image build, complicates local
    development where no image build happens, and duplicates version handling
    between static files and the server.
- **Inject the version into `index.html` when the server responds**
  - Pros: no additional browser request.
  - Cons: the server must parse and rewrite HTML, which is more fragile than
    serving immutable static files and harder to test.
- **Expose the version through a public `GET /api/version` endpoint and fetch
  it from the static frontend**
  - Pros: the static assets stay unchanged and cacheable; the server remains
    the single source of truth for `WASHABI_VERSION`; the endpoint is simple,
    public (like the library), and easy to test; the footer stays hidden if
    the request fails.
  - Cons: one small extra request per page load.

## Decision

The server exposes `GET /api/version` returning `{"version": "..."}` from its
configured version (`WASHABI_VERSION`, falling back to `dev` in local
development). The frontend fetches this endpoint on load and shows
`Version <version>` in the site footer, aligned to the right of the brand
line in small, muted, reduced-opacity monospace text. The element is hidden
until the version is loaded and stays hidden on fetch failure so that version
display never interferes with the library.

> **Update:** The requirements now demand that the version is visible without
> scrolling, so placing it in the normal footer flow is no longer sufficient.
> The version is still obtained from `GET /api/version`, but it is shown as a
> fixed viewport-corner badge; see
> [0051 — Keep the release version visible in a fixed viewport corner](0051-fixed-corner-version-badge.md).
