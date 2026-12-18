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

> **Update:** The plugin now uploads a zip export to the configured washabi
> server over HTTP instead of committing to GitHub; see
> [0022 — HTTP sync endpoint in the washabi server](0022-http-sync-endpoint-in-washabi-server.md).
> The plugin type, `OnLibraryUpdated` trigger, menu actions, and config/log
> locations remain unchanged.
