# Requirements

## General Requirements
- The project is called "Washabi". The name is derived from the phrase “Was habe ich,” which is pronounced “Was hab' i” in the South German dialect.
- The project's logo is a stylized wasabi root.
- Users of the project are able to view their game library in a web browser.
- The target audience are mature gamers with a serious interest in gaming and a large game library.

## Game Library
- The game library has a very modern web app UI with a consistent, thought-through design language. It uses a dark scheme (of course!) with bold, neon-like highlight colors.
- The game library should be able to handle up to 5000 games smoothly.
- The user can use a text search to show only the games with a matching title. The search is case-insensitive and only considers letters and digits. If the search term is not wrapped in `"` quotes, articles like "a" or "the" and coordinating conjunctions like "and" or "or" are removed from the search term". For example, a search for "command and CONQUER" (without quotes)  matches "Command & Conquer".
- Each game consists of the following metadata:
  - Title
  - Description
  - Thumbnail
  - Release year
  - Source library (e.g. Epic, Steam, GOG, ...). A game can have multiple source libraries, if it has been bought multiple times.
  - Critic score
  - Date added
  - Store links (multiple values)
  - Completion status (single value, same possible values as in Playnite)
  - Categories (multiple values, as set in Playnite)
- In the overview (searchable list of games) games are shown with their title, thumbnail picture, release year, critic score, and source libraries (no description).
- It is possible to set filters for all metadata list above, except title, description, and thumbnail.
- It is possible to sort by title, release year, critic score, and date added. Default is date added, descending (most recent additions show first).
- The thumbnail picture maintain more or less the the same ration as the (usual) thumbnail pictures of Playnite. Any additional information for a game is displayed on a semi-transparent overlay at the bottom of the thumbnail picture, so that the ration stays the same.
- Displayed on a computer screen with a 1920x1080 resolution, around 30 games are visible at once. Displayed on a smartphone, around 4 games are visible at once.
- Clicking on a game shows all available metadata in a detail view.
- The game library is accessible from the internet, as part of [simon-erhardt.de](https://github.com/Zeemee7/simon-erhardt.de). It uses the subdomain `games.simon-erhardt.de`. The integration into and the deployment to `simon-erhardt.de` is not part of this project.
- If the game library is empty, it shows the following games as examples. They are marked as such and are not displayed as soon as the library has real games from the user.
  - "Doom"
  - "Dune 2"
  - "Goblins 3"
- Washabi's release version is shown as subtle information that is visible without scrolling.

## Playnite integration
- The user's game library present in [Playnite](github.com/JosefNemec/Playnite) is synchronized with the Washabi game library:
  - Games that are present in Playnite but not in Washabi are added to Washabi.
  - Games not in Playnite (anymore) or hidden in Playnite but still in Washabi are removed from Washabi.
  - Washabi's required game metadata is taken from the game dataset in Playnite.
- The synchronization takes place automatically without any user interaction, when the user opens Playnite, after Playnite has updated all libraries and is done fetching metadata from its providers.
- Duplicates in Playnite are considered by using the results of Playnite's [DuplicateHider](https://github.com/felixkmh/DuplicateHider) extension. In Washabi, the game should exist only once, with multiple source libraries set. DuplicateHider is mentioned as requirement for the project.
- The synchronization is incremental, only games that match the following criteria are transferred from Playnite to Washabi:
  - The game is not part of Washabi's game library.
  - The game is missing a required metadata im Washabi.
  - The required metadata has been updated in Playnite (checking what has changed in comparison to Washabi should happen very fast).
- If the synchronization is cancelled, already transferred games should not be required to transfer again later.
- The synchronization is possible via HTTP, no matter how/where the game library runs (e.g. locally or on `simon-erhardt.de`).
- If a Playnite extension is part of the project:
  - It is a plugin, not a script (see the [Playnite extension introduction](https://api.playnite.link/docs/tutorials/extensions/intro.html) for a reasoning).
  - The plugin's name is "Washabi Sync".
  - The plugin's logo is the same as the project logo.
  - The plugin's author is "Simon Erhardt".
  - All configuration for the extension can be made in the respective settings UI in Playnite (at the most common place a user would expect it).
  - The plugin writes logs for its actions in a way and to the place where it's usual for Playnite plugins.
  - If something requires the user's attention (e.g. missing configuration or errors), it's added as a message that shows under the "bell" icon in Playnite, as other plugins do.
  - The plugin does not show any dialogs or popups to display messages.
  - During synchronization, the plugin shows the progress in Playnite's status bar (like "Synced 50/233 games to Washabi").
  - The plugin should detect automatically if the remote Washabi server and the plugin are compatible, and prevent synchronization if not.

## Deployment
- There is a release script that can be run on the developer machine. It creates a release version with `Major.Minor.Build.Revision` scheme, using the UTC date as major (`YYYYMMDD`), the UTC time as minor (`HHMMSS`), and `0` as build and revision, for example `20261218.230055.0.0` for a version created on 2026-12-18 23:00:55 UTC. It pushes main and adds/pushes a tag on the latest commit on `main` using that version number. Everytime such a tag is pushed, a GitHub release is created. On the release page, all release artifacts can be downloaded.
- If the project consists of a server part, it is deployed as a Docker image to GitHub. Docker images associated to a certain release are tagged with the release version.
- If the project consists of a Playnite extension, it is added as a release artifact. The extension's version and DLL file version correspond to the release version. There is a script that can be run on the dev machine to install the latest extension locally:
  1. Fetch the extension from the latest release.
  2. Extract the files.
  3. Replace all files in `/mnt/c/Users/simon/AppData/Roaming/Playnite/Extensions/washabi-playnite-plugin` with the extracted files.

## Security
- There is one single user.
- The user can view their game library without authentication.

## Repository
- Adhere to the guidelines of conventional commits, but use sentence case for the subject. Example: `feat: Add button`.
- The repository is hosted on GitHub.
- All dependencies (Docker, package manager, dependencies etc.) of the project are kept up-to-date with a cool-down phase of 4 days.
- The list of games and their metadata are not part of the repository.
