# 0037 — Normalized title search with stop words and quoted phrases

## Context

The requirement changed from fuzzy title search to text search where only
letters and digits are considered, case is ignored, and articles and
coordinating conjunctions are ignored unless the search is wrapped in `"`
quotes. For example, `command and CONQUER` must match `Command & Conquer`.
The library is still loaded into the browser as a JSON array and can contain
up to 5000 games, so search remains client-side and runs on every debounced
input event.

## Options

- **Server-side search endpoint**
  - Pros: can use an index for very large libraries.
  - Cons: adds a backend dependency and round-trips for a small in-memory
    dataset; incompatible with the static frontend architecture.
- **Keep subsequence (fuzzy) matching and strip stop words**
  - Pros: minimal change to existing code; forgiving input.
  - Cons: no longer matches the requirement's plain "matching title"
    semantics; subsequence matching produces many surprising matches (for
    example `g3` matching `Goblins 3`) and cannot express ignored stop words
    naturally.
- **Third-party search library**
  - Pros: configurable tokenization and ranking.
  - Cons: extra dependency and asset weight for a small deterministic rule;
    ranking is unnecessary when the result is a filtered grid.
- **Custom normalized substring matching in vanilla JavaScript**
  - Pros: no dependencies, deterministic, trivial to reason about and fast
    enough for 5000 titles.
  - Cons: no typo tolerance or relevance ranking; acceptable because the
    requirement asks only for matching titles.

## Decision

Normalize titles and search terms by lowercasing and removing all characters
except Unicode letters and digits. For an unquoted search term, split it into
letter/digit words, drop English articles (`a`, `an`, `the`) and coordinating
conjunctions (`for`, `and`, `nor`, `but`, `or`, `yet`, `so`), and concatenate
the remaining normalized words. For a search term wrapped in `"` quotes,
strip the quotes and keep all words, including articles and conjunctions.
A game matches when its normalized title contains the normalized search term
as a contiguous substring. An empty normalized term shows all games.

This supersedes
[0004 — Client-side fuzzy title search](../obsolete/0004-client-side-fuzzy-title-search.md).
