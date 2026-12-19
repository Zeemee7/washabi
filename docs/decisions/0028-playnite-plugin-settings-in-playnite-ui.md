# 0028 — Configure the Playnite plugin in Playnite's settings UI

## Context

The requirements now state that all configuration of the Playnite extension
must be available in Playnite's standard settings UI at the place a user would
expect it. Previously, the plugin required users to create and edit
`config.json` manually in its user data directory (or next to the plugin DLL).
The plugin also still exposed a legacy "Export library for Washabi" menu item
from the obsolete offline export workflow.

## Options

- **Keep manual `config.json` editing**
  - Pros: no UI code; existing configuration format stays untouched.
  - Cons: violates the explicit settings UI requirement and asks users to edit
    a file inside an application data folder.
- **Implement Playnite plugin settings (`ISettings` + WPF `UserControl`) backed
  by `LoadPluginSettings` / `SavePluginSettings`**
  - Pros: standard Playnite UI and Save/Cancel/validation workflow; persists
    through the official API; supports migration from the existing
    `serverUrl` / `syncToken` keys; no extra dependencies.
  - Cons: adds a small amount of WPF view code to the plugin project.
- **Build a separate settings editing tool or web settings page**
  - Pros: no WPF code.
  - Cons: unnecessary moving parts and not where Playnite users expect plugin
    settings.

## Decision

The plugin sets `GenericPluginProperties.HasSettings = true`, overrides
`GetSettings` and `GetSettingsView`, and exposes a settings object with
`ServerUrl` and `SyncToken` fields (retaining the existing `serverUrl` and
`syncToken` persistence names). The settings view is a code-only WPF
`UserControl` with a URL text box and masked token input; `VerifySettings`
validates the absolute http(s) URL and requires a token.

Settings are loaded and saved through Playnite's `LoadPluginSettings` and
`SavePluginSettings` APIs. If no saved plugin settings exist, a legacy
`config.json` next to the plugin DLL is read once as a migration fallback.
The obsolete "Export library for Washabi" menu item and its export copy code
are removed; the manual "Sync library to Washabi" action remains and the
offline CLI stays available for server/test use.
