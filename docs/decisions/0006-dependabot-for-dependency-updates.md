# 0006 — Dependabot for dependency updates

## Context

The requirements now state that the repository is hosted on GitHub and that
all dependencies of the project are kept up-to-date by Dependabot. The project
currently has no third-party runtime dependencies: the frontend is plain
HTML/CSS/JavaScript and the tests use only Python's standard library.

## Options

- **No configuration until dependencies exist**
  - Pros: nothing to maintain while the project is dependency-free.
  - Cons: does not satisfy the requirement explicitly; new manifests or
    workflows would stay unmanaged until someone remembers to configure
    Dependabot later.
- **GitHub Actions workflow with a third-party update bot**
  - Pros: flexible scheduling and custom grouping.
  - Cons: extra workflow and third-party action to trust; duplicates a
    GitHub-native feature.
- **GitHub-native Dependabot configuration (`.github/dependabot.yml`)**
  - Pros: built into GitHub, no extra code or secrets, keeps manifests and
    GitHub Actions up-to-date automatically, and can be extended as the
    project gains ecosystems.
  - Cons: only covers ecosystems that have manifests/workflows; currently
    there is nothing for it to update.

## Decision

Add `.github/dependabot.yml` (version 2) configured for the `github-actions`
and `pip` ecosystems at the repository root with a weekly schedule. These
cover GitHub Actions workflows and any Python dependencies added alongside the
existing Python test suite. Additional ecosystems (for example `npm`) should
be added if the project introduces the corresponding manifests.
