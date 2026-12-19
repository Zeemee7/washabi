# 0025 — Stable Playnite game identity for incremental sync

## Context

Incremental synchronization requires deciding which Playnite games are
already present in Washabi without transferring their metadata. The previous
full-replacement sync derived Washabi game IDs from title slugs and did not
store the Playnite game identifier. Renaming a game in Playnite would therefore
look like removing one game and adding another. Existing deployed libraries
already contain games stored without a Playnite identifier.

## Options

- **Identify games only by title slug**
  - Pros: no schema or export change; readable IDs.
  - Cons: a title rename causes a remove and re-add, transferring the game
    again; duplicate titles need ambiguous title matching.
- **Identify games only by Playnite GUID**
  - Pros: stable across title changes; unambiguous for duplicates.
  - Cons: every existing library entry without a stored GUID would be
    transferred again after upgrading, and manual exports without Playnite
    GUIDs could not be matched.
- **Store the Playnite GUID, with normalized-title fallback**
  - Pros: stable identity for synced games, including renames; existing
    libraries and generic exports without GUIDs continue to match by title
    without migration or re-transfer; readable title-slug IDs stay unchanged.
  - Cons: two matching paths to maintain; legacy title matching is inherently
    ambiguous for duplicate titles (handled one-to-one in input order).

## Decision

The Playnite plugin exports each game's stable Playnite GUID as `Id`
(`game.Id.ToString()`), while Washabi's normalized library records store it as
`playniteId` (or `null` for exports without an ID). Matching a Washabi game
with an incoming Playnite game works as follows:

- If both sides have a `playniteId`, compare them case-insensitively; a
  difference means a distinct game even when titles are equal.
- If either side lacks a `playniteId` (legacy library entries or manual
  exports), fall back to comparing whitespace-collapsed case-insensitive
  titles. Matches are consumed one-to-one so duplicate titles can still be
  added and removed individually.

Washabi's readable `id` field remains a unique lowercase ASCII title slug
(`doom`, `doom-2`, ...) used for URLs, thumbnail filenames, and the frontend;
the Playnite GUID is only an internal synchronization key.

> **Update:** When DuplicateHider groups duplicate copies, the canonical
> non-hidden copy's Playnite GUID is used as the game's identity and hidden
> copies are merged into it as source libraries; see
> [0032 — Use DuplicateHider results for duplicates and hidden games](0032-duplicatehider-source-merging.md).
