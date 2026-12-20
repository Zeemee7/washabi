# 0045 — Default sort by date added descending

## Context

The overview could previously be sorted by title, release year, critic score,
and date added, defaulting to title ascending. The requirements now specify that
the default is date added, descending, so the most recent additions appear
first.

## Options

- **Date added descending**
  - Pros: surfaces newly synchronized games, which matches how the library grows
    and is the explicit requirement; makes recently added games immediately
    visible without changing any control.
  - Cons: older games are pushed to later pages; users who prefer alphabetical
    order must change the sort control.
- **Title ascending**
  - Pros: stable, predictable alphabetical browsing.
  - Cons: contradicts the requirement and hides recent additions deep in the
    library.
- **Remember the last chosen sort (local storage)**
  - Pros: preserves a returning user's preference.
  - Cons: not required, introduces persistent client state and makes the
    default behavior non-deterministic; skipped.

## Decision

The sort field defaults to date added and the sort direction defaults to
descending. The initial UI state is rendered in the HTML (`selected` option and
downward direction button with the appropriate accessible label) and mirrored
in the script state so the controls are consistent before and after the first
render. Missing date-added values still sort last.
