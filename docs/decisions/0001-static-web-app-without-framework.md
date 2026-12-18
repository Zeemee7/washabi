# 0001 — Static web app without a framework

## Context

The application only needs to display a small, fixed game library in a web
browser for a single user on a local or self-hosted machine. There is no
authentication, no write access, and no dynamic server-side logic.

## Options

- **Full-stack framework (e.g. Next.js, Django, Rails)**
  - Pros: built-in routing, templating, ORM, auth support for future growth.
  - Cons: heavy toolchain, dependencies, build step, and operational overhead
    far beyond what is needed for reading three games.
- **Single-page app framework (React, Vue, Svelte)**
  - Pros: component model and ecosystem for large interactive UIs.
  - Cons: requires a bundler/toolchain and adds complexity without meaningful
    benefit for a read-only list of three cards.
- **Static HTML/CSS/vanilla JavaScript**
  - Pros: zero dependencies, no build step, runs from any static file server,
    fast and accessible by default, easy to understand.
  - Cons: needs a little manual DOM code; no built-in component abstraction.

## Decision

Use a static web app written in plain HTML, CSS, and vanilla JavaScript (ES
modules). It is served by any static web server (Python's `http.server` is
documented for local use). This is the simplest solution that fully satisfies
the requirements and keeps the door open to adding a backend later if the
library becomes dynamic or multi-user.


> **Update:** The library can now contain up to 5000 games; the static
> architecture stays unchanged and rendering is incremental (see
> [0014 — Incremental game card rendering](0014-incremental-game-card-rendering.md)).
