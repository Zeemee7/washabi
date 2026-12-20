# 0043 — Overview filters and sorting

## Context

The overview must keep showing title, thumbnail, release year, critic score, and
source libraries, while allowing filters for every metadata field except title,
description, and thumbnail (release year, source library, critic score, date
added, store links, completion status, categories) and sorting by title, release
year, critic score, and date added. The library can contain up to 5000 games, and
the dense grid must still show around 30 games on a 1920x1080 desktop and around
4 on a smartphone.

## Options

- **Dedicated filter sidebar**
  - Pros: always visible and room for many controls.
  - Cons: permanently consumes width and reduces the number of poster
    columns, conflicting with the overview density requirement, and is awkward
    on smartphones.
- **Multi-select checkbox panel for every field**
  - Pros: can combine several values within one dimension (for example Steam
    and GOG together).
  - Cons: much more UI state and vertical space; harder to scan for large
    category/store lists; not required by the requirements.
- **Expandable single-select filter panel plus compact sort toolbar in the
  existing search area**
  - Pros: preserves grid density when collapsed, keeps all filters accessible
    in one place, works on desktop and mobile, requires no dependencies, and
    filtering 5000 in-memory games on change remains fast.
  - Cons: one active value per metadata dimension; users must clear a filter
    to switch values, and date-added filtering is by year rather than an
    arbitrary range.

## Decision

Add a compact toolbar below the search field with a sort field selector (title,
release year, critic score, date added) and an ascending/descending toggle.
Alongside it, a collapsible `Filters` panel contains one `<select>` per
filterable metadata dimension: release year, source library, critic score, date
added, store link, completion status, and category. Each select has an "any"
option and an option for games missing that metadata (for example "Unknown
year", "Unrated", "No status"). Critic score uses buckets (90+, 80+, 70+, 60+,
below 60, unrated). Date added uses the year of the stored UTC timestamp.
Store-link options use the link name, falling back to its hostname. A badge
shows the number of active filters and a button clears them. Filter options are
derived from the loaded library and only rebuilt when the library changes.

Search, filters, and sorting combine client-side. Summary cards display the
release year and critic score alongside the title and source libraries; other
metadata is not added to the card to preserve the specified overlay content and
grid density. Missing values sort last in either direction, with title as the
stable tie-breaker. The default sort order is defined in
[0045 — Default sort by date added descending](0045-default-sort-by-date-added-descending.md).
