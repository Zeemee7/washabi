# 0006 — Dependabot for dependency updates

## Context

The requirements state that the repository is hosted on GitHub and that all
dependencies (Docker images, package managers, dependencies, and so on) are
kept up-to-date by Dependabot with a cool-down phase of 4 days. The project has
no third-party runtime dependencies: the frontend is plain HTML/CSS/JavaScript
and the tests use only Python's standard library. It does, however, have
GitHub Actions workflows, a Python test suite, and a Dockerfile whose base
image is a dependency.

## Options

- **No configuration until dependencies exist**
  - Pros: nothing to maintain while the project is dependency-free.
  - Cons: does not satisfy the requirement explicitly; workflows, tests, and
    Docker base images would stay unmanaged until someone remembers to
    configure Dependabot later.
- **GitHub Actions workflow with a third-party update bot**
  - Pros: flexible scheduling and custom grouping.
  - Cons: extra workflow and third-party action to trust; duplicates a
    GitHub-native feature and would need custom cool-down logic.
- **GitHub-native Dependabot configuration (`.github/dependabot.yml`)**
  - Pros: built into GitHub, no extra code or secrets, keeps workflows,
    Python dependencies, and Docker base images up-to-date automatically, and
    supports a per-ecosystem cool-down natively.
  - Cons: only covers ecosystems that have manifests/workflows; pull requests
    must still be reviewed and merged.

## Decision

Configure `.github/dependabot.yml` (version 2) for the `github-actions`,
`pip`, and `docker` ecosystems at the repository root with a weekly schedule.
Each ecosystem declares `cooldown.default-days: 4` so new releases are only
offered after the required 4-day cool-down phase. Additional ecosystems (for
example `npm`) should be added if the project introduces the corresponding
manifests.


> **Update:** The Playnite plugin adds a NuGet dependency (`PlayniteSDK` in
> `playnite/`), so a `nuget` entry with the same weekly schedule and 4-day
> cool-down was added for `/playnite`.
