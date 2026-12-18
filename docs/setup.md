# Setup

## Local development

No build step or dependencies are required. Serve the repository root with any
static web server, for example Python's built-in server:

```sh
python3 -m http.server 8000
```

Then open <http://localhost:8000>. The repository contains no game data, so
the page shows the marked example games until you synchronize a Playnite
export locally (see below).

## Tests

```sh
python3 -m unittest discover -s tests
```

## Playnite synchronization

The `playnite/` folder is a C# `GenericPlugin` project (targeting .NET
Framework 4.6.2 with `PlayniteSDK`). To install or update it:

1. Download `washabi-playnite-plugin-<version>.zip` from the latest
   [GitHub release](https://github.com/Zeemee7/washabi/releases) (the
   extension version corresponds to the TrunkVer release version), or build it
   locally with the .NET SDK:

   ```sh
   dotnet build playnite/Washabi.Playnite.csproj --configuration Release
   ```

2. Extract the release zip, or copy the contents of
   `playnite/bin/Release/net462/` (`extension.yaml`, `Washabi.Playnite.dll`,
   and `Playnite.SDK.dll`), into Playnite's extensions directory:
   - Portable Playnite: `<Playnite folder>/Extensions/washabi-exporter/`
   - Installed Playnite: `%AppData%\Playnite\Extensions\washabi-exporter/`

3. Create `config.json` in the plugin's user data directory — for installed
   Playnite `%AppData%\Playnite\ExtensionsData\a6084ec8-32aa-44ea-b226-634e2058a5b6\config.json`
   (portable: the Playnite data folder's `ExtensionsData\a6084ec8-32aa-44ea-b226-634e2058a5b6\`)
   — with a fine-grained GitHub PAT that has `contents: write` access to the
   washabi repository (see `playnite/config.example.json`):

   ```json
   {
     "githubToken": "github_pat_...",
     "repository": "Zeemee7/washabi",
     "branch": "main"
   }
   ```

   `repository` and `branch` are optional and default to the values above. A
   `config.json` next to the plugin DLL is also accepted as a legacy fallback;
   the user data directory is preferred because Playnite replaces extension
   folders on updates.
4. Restart Playnite. On every `OnLibraryUpdated` event (after libraries and
   metadata providers finish updating), the plugin commits `import/` to GitHub
   in the background. The `Sync and Publish` workflow runs
   `scripts/sync_playnite.py`, removes `import/` and commits only that
   removal, runs the tests, and publishes the Docker image with the generated
   `data/games.json` and `data/thumbnails/` inside it (those generated files
   are git-ignored and not part of the repository). No user interaction is
   required. Failures are logged to
   `sync.log` in the plugin's user data directory.

The Extensions menu also offers **Sync library to washabi** (manual push) and
**Export library for washabi** (writes a JSON file plus `thumbnails/` for the
offline CLI).

### Offline CLI sync

`scripts/sync_playnite.py` still works standalone with any Playnite JSON export
(containing a `games` array, or a bare array, with Playnite-style fields such
as `Name`, `Description`, `Genres`, `ReleaseDate`, and `Thumbnail`/`CoverImage`):

```sh
python3 scripts/sync_playnite.py path/to/playnite-export.json
```

It replaces `data/games.json` and `data/thumbnails/` with the games from
Playnite, maps title/description/genre/year/thumbnail, reports added, updated,
and removed games, and removes stale thumbnails. Local covers referenced by
the export are copied; missing or unsupported thumbnails use
`assets/thumbnail-placeholder.svg`. Use `--output` for a different JSON path.
Invalid exports are rejected without touching the existing library.

## Releasing

From a checkout with push access to the repository, run:

```sh
scripts/release.sh
```

The script fetches the latest commit on `main`, creates a
[TrunkVer](https://trunkver.org) tag
`<UTC timestamp>.0.0-g<short-sha>-local`, and pushes it. The tag push triggers
`.github/workflows/release.yml`, which validates the tag and that its commit is
on `main`, runs the tests, stamps the Playnite plugin manifest version, builds
and packages the plugin, tags the commit's Docker image with the release
version, and creates a GitHub release with generated notes and the plugin zip
attached. Only create releases whose commit has already been published
successfully by the `Sync and Publish` workflow (the release workflow waits for
the commit image to appear).

## Deployment

The project ships a `Dockerfile` that serves the static site with
`nginx:1.31.11-alpine` on port 80. On every push to `main` (and via manual
dispatch), `.github/workflows/publish.yml` syncs a Playnite import if present,
runs the tests, and publishes the image to GitHub Container Registry as
`ghcr.io/zeemee7/washabi` with the tags `latest` and the commit SHA. The
release workflow in `.github/workflows/release.yml` tags that commit image with
the TrunkVer release version (see the Releasing section). Both workflows use the
built-in `GITHUB_TOKEN` (`contents: write` and `packages: write`); no deployment
secrets are required.

Integration into and deployment to the `simon-erhardt.de` server (serving the
image at `games.simon-erhardt.de`, including DNS, TLS, and Traefik routing) are
not part of this project. For local testing:

```sh
docker build -t washabi .
docker run --rm -p 8080:80 washabi
```
