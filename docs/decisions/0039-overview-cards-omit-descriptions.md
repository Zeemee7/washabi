# 0039 — Overview cards omit game descriptions

## Context

The requirements now state that in the overview (searchable list of games),
games are shown with their title, thumbnail picture, release year, and source
libraries, and explicitly without description. Game descriptions remain part
of a game's metadata and are still synchronized, stored, and fingerprinted, but
the overview cards must not display them.

## Options

- **Remove descriptions from game data and sync**
  - Pros: less data stored and transferred.
  - Cons: contradicts the requirement that each game has a description; would
    require schema, plugin, and sync changes; removes information users may
    want in a future detail view.
- **Keep descriptions in data, hide them in the overview with CSS**
  - Pros: minimal DOM change.
  - Cons: leaves unused DOM text and styling for up to 5000 cards, wasting
    rendering and layout work and risking the text becoming visible.
- **Keep descriptions in data, omit them when building overview cards**
  - Pros: satisfies the requirement directly, removes the unused card DOM and
    CSS, and keeps descriptions available for storage, sync, and future views.
  - Cons: descriptions are currently not visible anywhere in the web app;
    acceptable because the requirements only define the overview.

## Decision

Descriptions stay in the metadata schema and sync pipeline, but
`createGameCard` in `app.js` no longer renders them and the `.game-description`
CSS rule is removed. Overview cards show only thumbnail, title, release year,
source libraries, and the example badge. The card's intrinsic size estimate is
adjusted to the shorter content.

Descriptions are now displayed in the game detail view; see
[0047 — Game detail view as an accessible modal dialog](0047-game-detail-view.md).
