# 0035 — Playnite-native logging and notifications

## Context

The requirements now state that the Playnite plugin must write its logs where
Playnite plugins usually write them, must report items needing the user's
attention (such as missing configuration or errors) through Playnite's bell
notifications, and must not show dialogs or popups for messages. Previously
the plugin logged to both Playnite's `ILogger` and its own `sync.log` file in
the plugin user data directory, and the manual sync action displayed completion
or failure messages with `Dialogs.ShowMessage`.

## Options

- **Keep the custom `sync.log` and convert dialogs to notifications**
  - Pros: preserves a separate log file.
  - Cons: duplicates Playnite's logging location and rotation; the
    requirements ask for the usual Playnite plugin log place.
- **Use Playnite's `ILogger` exclusively and `INotificationsAPI` for feedback**
  - Pros: logs go to Playnite's standard plugin log through
    `LogManager.GetLogger()`; notifications appear under Playnite's bell icon
    with `NotificationType.Info`/`Error`; no dialogs or popups; stable
    notification IDs replace previous messages instead of piling up; works in
    desktop and fullscreen modes.
  - Cons: Playnite's notification API only has `Info` and `Error` severities,
    and long messages may be truncated by Playnite's notification panel.

## Decision

Remove the custom `sync.log` writer and all use of `Dialogs.ShowMessage` and
progress dialogs from the plugin. All action logging uses
the `ILogger` returned by `LogManager.GetLogger()`. Errors and missing
configuration are added as `NotificationType.Error` notifications under a
stable ID (`washabi-sync-error`), which is removed after the next successful
sync. A successful manual sync adds an informational notification under
`washabi-sync-result`; automatic syncs only update the status bar and logs
unless they need attention.
