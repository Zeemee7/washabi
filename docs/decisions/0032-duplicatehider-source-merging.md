# 0032 — Use DuplicateHider results for duplicates and hidden games

## Context

Playnite can contain the same game multiple times (for example bought on both
Steam and GOG), and hidden games must not remain in Washabi. The requirements
state that duplicates must be handled using Playnite's DuplicateHider
extension, that a game exists only once in Washabi, and that its multiple
source libraries are collected. DuplicateHider hides duplicate copies and
keeps one visible copy per group, using its source priority, replacement
filters, and custom groups.

## Options

- **Reimplement DuplicateHider's name matching and source priority**
  - Pros: no reflection; independent of extension internals.
  - Cons: would drift from DuplicateHider's rules (replacement filters,
    custom groups, priority overrides) and duplicate its logic.
- **Read DuplicateHider's live duplicate groups via reflection**
  - Pros: uses the extension's actual results, including filters, custom
    groups, and priority choices; no compile-time dependency on the third-party
    assembly; works with the installed plugin instance.
  - Cons: depends on the extension's internal `GuidToCopies`/`Index` property
    names (with a fallback that excludes hidden games without merging).
- **Use only the `Hidden` flag and group hidden games by equal title**
  - Pros: simple.
  - Cons: cannot distinguish custom groups or normalized title matches, and
    could wrongly merge an unrelated manually hidden game.

## Decision

The "Washabi Sync" plugin reads DuplicateHider's current copy groups by
reflection from the running DuplicateHider plugin (ID
`382f8003-8ed0-4e47-ae93-05b43c9c6c32`), preferring `GuidToCopies` and falling
back to `Index`. For each group, the non-hidden member is the canonical game
exported to Washabi; its `sourceLibraries` are the case-insensitive union of
the sources of all copies in the group (hidden duplicates included). Groups
with no visible member and hidden games outside any group are not exported.
All non-hidden games not managed by DuplicateHider are exported individually.
Reconciliation sends only these canonical visible games, so games hidden or
removed in Playnite are removed from Washabi. DuplicateHider is therefore a
documented prerequisite; if its groups cannot be read, the plugin logs a
warning and still excludes hidden games without merging sources.
