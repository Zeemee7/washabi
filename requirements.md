# Requirements

## General Requirements
- The project is called "washabi". The name is derived from the phrase “Was habe ich,” which is pronounced “Was hab' i” in the South German dialect.
- The project's logo is a stylized wasabi root.
- Users of the project are able to view their game library in a web browser.
- The target audience are mature gamers with a serious interest in gaming and a large game library.

## Game Library
- The game library should be able to handle up to 5000 games smoothly.
- The user can use a fuzzy text search: Only the games with a matching title are displayed.
- Each game consists of the following metadata:
  - Title
  - Description
  - Thumbnail
- The game library is accessible from the internet, as part of [simon-erhardt.de](https://github.com/Zeemee7/simon-erhardt.de). It uses the subdomain `games.simon-erhardt.de`. The integration into and the deployment to `simon-erhardt.de` is not part of this project.
- If the game library is empty, it shows the following games as examples. They are marked as such and are not displayed as soon as the library has real games from the user.
  - "Doom"
  - "Dune 2"
  - "Goblins 3"

## Playnite integration
- The user's game library present in [Playnite](github.com/JosefNemec/Playnite) is synchronized with the washabi game library:
  - Games that are present in Playnite but not in washabi are added to washabi.
  - Games not in Playnite (anymore) but still in washabi are removed from washabi.
  - Washabi's required game metadata is taken from the game dataset in Playnite.
- The synchronization takes place automatically without any user interaction, when the user opens Playnite, after Playnite has updated all libraries and is done fetching metadata from its providers.
- The synchronization is incremental, only games that are not part of washabi's game library are transferred from Playnite to washabi.
- If the synchronization is cancelled, already transferred games should not be required to transfer again later.
- The synchronization is possible via HTTP, no matter how/where the game library runs (e.g. locally or on `simon-erhardt.de`).
- If a Playnite extension is part of the project, it is a plugin, not a script (see the [Playnite extension introduction](https://api.playnite.link/docs/tutorials/extensions/intro.html) for a reasoning.

## Deployment
- There is a release script that can be run on the developer machine. It creates a release version number based on [TrunkVer](https://trunkver.org) , but without the source ref and build ref. Example: Instead of `20261218230055.0.0-g9fbefd7-local`, the version is `20261218230055.0.0`. If any step requires a `Major.Minor.Build.Revision` scheme for the version, append a `.0` as revision. Create a tag on the latest commit on `main` using that version number. Everytime such a tag is pushed, a GitHub release is created. On the release page, all release artifacts can be downloaded.
- If the project consists of a server part, it is deployed as a Docker image to GitHub. Docker images associated to a certain release are tagged with the release version.
- If the project consists of a Playnite extension, it is added as a release artifact. The extension's version corresponds to the release version.

## Security
- There is one single user.
- The user can view their game library without authentication.

## Repository
- Adhere to the guidelines of conventional commits, but use sentence case for the subject. Example: `feat: Add button`.
- The repository is hosted on GitHub.
- All dependencies (Docker, package manager, dependencies etc.) of the project are kept up-to-date with a cool-down phase of 4 days.
- The list of games and their metadata are not part of the repository.
