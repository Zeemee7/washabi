# 0013 — Playnite integration as a C# generic plugin

## Context

The requirements now state that any Playnite extension in the project must be
a plugin rather than a script. Playnite also warns that PowerShell script
extensions are being removed in Playnite 11. The existing extension was a
PowerShell script extension (`ExportWashabi.psm1` with `Type: Script`) that
implemented `OnLibraryUpdated` and two menu entries. It must keep the same
automatic sync behavior, GitHub commit flow, and optional manual sync/export
actions.

## Options

- **Keep the PowerShell script extension**
  - Pros: already implemented and proven; no build toolchain needed.
  - Cons: violates the explicit requirement and will stop being supported in
    Playnite 11.
- **C# `GenericPlugin` targeting .NET Framework 4.6.2**
  - Pros: officially supported extension type with the same event and main
    menu capabilities as scripts; ships as a normal `.dll` for any Playnite
    10.x version; PlayniteSDK already provides logging, serialization, and API
    access; no extra runtime services.
  - Cons: adds a compiled C# project, a PlayniteSDK NuGet dependency, and a
    `dotnet build` step to set up and CI.
- **C# library or metadata plugin**
  - Pros: can import games from external services or provide metadata during
    Playnite's library updates.
  - Cons: wrong extension category for exporting the existing library;
    introduces unnecessary importer/provider lifecycle complexity.

## Decision

Replace the PowerShell script with a C# `GenericPlugin` in `playnite/`
(`Washabi.Playnite.csproj`, target `net462`, `PlayniteSDK` 6.20.0) and set
`extension.yaml` to `Type: GenericPlugin` with `Module: Washabi.Playnite.dll`.
The plugin overrides `OnLibraryUpdated` to run the automatic sync in the
background and exposes the same two Extensions menu items (manual sync and
offline JSON export). The GitHub Git Data API commit flow and the Python sync
CLI/workflow remain unchanged.

Configuration is read from `config.json` in the plugin's user data directory
(`GetPluginUserDataPath()`, which survives extension updates), with a fallback
to `config.json` next to the plugin DLL for existing setups. The sync log is
written to `sync.log` in the plugin user data directory. The GitHub Actions
workflow builds the plugin with the .NET SDK, and Dependabot tracks the NuGet
dependency with the same 4-day cool-down as the other ecosystems.

> **Update:** The plugin now uploads a zip export to the configured Washabi
> server over HTTP instead of committing to GitHub; see
> [0022 — HTTP sync endpoint in the Washabi server](0022-http-sync-endpoint-in-washabi-server.md).
> The plugin type, `OnLibraryUpdated` trigger, menu actions, and config/log
> locations remain unchanged.
>
> **Update:** Configuration is now edited in Playnite's standard plugin
> settings UI instead of manual `config.json` files, and the legacy offline
> export menu item was removed; see
> [0028 — Configure the Playnite plugin in Playnite's settings UI](0028-playnite-plugin-settings-in-playnite-ui.md).
> Plugin branding and the DLL file version are covered by
> [0029](0029-playnite-plugin-branding-and-logo.md) and
> [0030](0030-playnite-dll-file-version.md).
>
> **Update:** The custom `sync.log` file was removed; the plugin now logs
> exclusively through Playnite's standard `ILogger` and reports errors and
> results through Playnite's notification API and status bar; see
> [0035 — Playnite-native logging and notifications](0035-playnite-native-logging-and-notifications.md)
> and [0036 — Playnite status bar progress via the main view model](0036-playnite-status-bar-progress.md).
