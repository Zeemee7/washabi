# 0036 — Playnite status bar progress via the main view model

## Context

The requirements now state that during synchronization the plugin must show
progress in Playnite's status bar (for example
`Synced 50/233 games to Washabi`). PlayniteSDK 6.20.0 does not expose a
dedicated status-bar API on `IPlayniteAPI` or `IMainViewAPI`; Playnite's top
panel (its progress/status area) binds to `ProgressStatus`, `ProgressValue`,
`ProgressTotal`, and `ProgressActive` on the main view model
(`MainViewModelBase`, exposed as the main window's `DataContext` in both
desktop and fullscreen modes).

## Options

- **Use `Dialogs.ActivateGlobalProgress`**
  - Pros: official SDK API with progress text and cancellation.
  - Cons: shows a modal/fullscreen progress popup, which violates the
    requirement not to show dialogs or popups for messages, and blocks the
    user.
- **Add a custom top-panel or sidebar plugin item with progress**
  - Pros: official plugin UI integration.
  - Cons: not Playnite's built-in status/progress display, requires
    persistent UI registration, and does not match the requested status-bar
    progress text.
- **Set the main view model's status-bar properties via reflection**
  - Pros: updates Playnite's actual built-in progress/status display with the
    requested text and progress bar; no dialogs; works for desktop and
    fullscreen; degrades silently with a one-time warning if the host model is
    unavailable.
  - Cons: relies on Playnite's non-SDK view-model property names, so a future
    Playnite rename would disable the status text until updated.

## Decision

`PlayniteStatusBar` updates the main window's data context through reflection
on the UI dispatcher, setting `ProgressTotal`, `ProgressValue`,
`ProgressStatus` to `Synced <done>/<total> games to Washabi`, and
`ProgressActive = true` while syncing, then setting `ProgressActive = false`
when sync finishes or fails. The total is the number of canonical visible
Playnite games; already up-to-date games count immediately and each uploaded
batch advances the count until reconciliation completes. Calls are queued with
`Dispatcher.BeginInvoke` so the plugin does not race Playnite clearing its own
progress display at the end of a library update. Failures to find or update
the status bar are logged once and never break synchronization.
