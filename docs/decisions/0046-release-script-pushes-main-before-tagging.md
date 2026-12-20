# 0046 — Release script pushes main before tagging

## Context

The release requirements now state that the release script pushes `main` and
adds and pushes the release tag on the latest commit on `main`. Previously,
`scripts/release.sh` fetched remote `main` and tagged that commit without
pushing anything, so unpushed local commits were silently excluded from the
release. Since a release tag triggers the release workflow, which also waits
for the `Publish` workflow to build the commit's Docker image, the tagged
commit must be reachable on `main` at the remote.

## Options

- **Keep fetching remote `main` and tagging it**
  - Pros: no change to the script; never pushes unintended local commits.
  - Cons: contradicts the requirement that the script pushes `main`; releases
    omit unpushed local commits, which is surprising when running the release
    script after committing locally.
- **Push local `main`, then tag and push its latest commit**
  - Pros: matches the requirement literally; the release always covers the
    developer's latest commit on `main`; `git push` rejects non-fast-forward
    updates, so remote history is never overwritten; the commit is on the
    remote before the tag triggers the release workflow.
  - Cons: the developer must ensure local `main` is the intended release
    state and must have push access to the branch as well as tags.

## Decision

`scripts/release.sh` derives the UTC date/time version
(`YYYYMMDD.HHMMSS.0.0`), checks that the tag does not already exist on the
remote, pushes local `main` to the remote branch, tags the local `main` commit
with the version, and pushes the tag. The release workflow therefore always
builds the commit just pushed to `main`.
