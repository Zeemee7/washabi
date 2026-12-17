# 0002 — JSON file as game data source

## Context

The game library currently consists of three fixed entries. The data must be
readable by the browser and easy to extend when more games are added.

## Options

- **Hard-coded HTML cards**
  - Pros: no JavaScript fetch and works without JavaScript.
  - Cons: duplicated markup, tedious to maintain, and mixes data with
    presentation.
- **Database**
  - Pros: querying, updates, and concurrent access.
  - Cons: requires a server, schema, and operations for a read-only list of
    three entries; clearly over-engineered.
- **Static JSON file fetched by the client**
  - Pros: data separated from presentation, trivially editable, readable by
    any tool, works with a purely static deployment. Also supports rendering
    a graceful loading/error state in the UI.
  - Cons: requires JavaScript and an HTTP server (files cannot be fetched
    over `file://`).

## Decision

Store the library in `data/games.json` and render it client-side in `app.js`.
Each game has an `id`, `title`, `genre`, `year`, and `description`. If the
library later becomes editable or requires server-side business logic, this
file can be replaced by an API without changing the page structure.


> **Update:** [0009 — Thumbnails as static files](0009-thumbnails-as-static-files.md)
> extends the game schema with a `thumbnail` field stored in `data/thumbnails/`.
