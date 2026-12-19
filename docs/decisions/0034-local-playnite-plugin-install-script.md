# 0034 — Local Playnite plugin install script

## Context

The requirements add a dev-machine script that installs the latest Playnite
extension locally: it fetches the extension from the latest GitHub release,
extracts the files, and replaces all files in
`/mnt/c/Users/simon/AppData/Roaming/Playnite/Extensions/washabi-playnite-plugin`.
The extension zip is published as a GitHub release asset named
`washabi-playnite-plugin-<version>.zip`. The repository is private, and its
release assets are only downloadable with authentication; the developer
machine already has an authenticated GitHub CLI (`gh`) available.

## Options

- **Bash script using `gh release download`, `curl`, and `unzip`**
  - Pros: short and familiar from the existing `scripts/release.sh`.
  - Cons: additional `unzip` dependency; safe archive validation and atomic
    directory replacement require more fragile shell code; harder to unit
    test.
- **Python script calling the GitHub REST API unauthenticated or with a token
  environment variable**
  - Pros: no CLI dependency; straightforward JSON asset selection.
  - Cons: unauthenticated requests to the private repository return HTTP 404;
    private asset downloads need authentication and redirect handling (the
    `browser_download_url` is not usable directly); requires the developer to
    manage another token.
- **Extend `scripts/release.sh` or `scripts/plugin_release.py`**
  - Pros: no additional script file.
  - Cons: mixes creating releases with installing them, and `release.sh` is
    intentionally focused on tagging/pushing.
- **Python standard-library script using `gh release download` and `zipfile`**
  - Pros: `gh` handles authentication and selects the latest release;
    Python `zipfile` makes safe extraction and atomic staging/backup
    replacement straightforward and testable; consistent with the other
    Python tooling.
  - Cons: depends on an authenticated GitHub CLI on the dev machine (already
    required for the repository's release workflow).

For the target directory, hard-coding the required WSL path is simplest, but
a `--target` option keeps the script usable for portable or non-WSL Playnite
installations without changing the default behavior.

## Decision

`scripts/install_plugin.py` is a Python standard-library CLI script that runs
`gh release download --repo Zeemee7/washabi --pattern
'washabi-playnite-plugin-*.zip' --dir <temp>` to fetch the plugin zip from the
latest release, requiring an authenticated `gh` CLI. It then safely extracts
the archive into a staging directory next to the target. Paths that are
absolute, traverse with `..`, contain backslashes/colons, duplicate entries,
or resolve outside the staging directory are rejected.

The staging directory replaces the target directory via a rename (with a
temporary backup and rollback on failure), so stale files are removed and a
failed extraction leaves the previous installation untouched. If Playnite is
running and locks the installed DLL, the script keeps the existing
installation and reports that Playnite must be closed before retrying. The default
target is the path required by the requirements,
`/mnt/c/Users/simon/AppData/Roaming/Playnite/Extensions/washabi-playnite-plugin`,
and `--target` overrides it for other installations.
