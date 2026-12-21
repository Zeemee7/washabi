const list = document.getElementById("game-list");
const status = document.getElementById("status");
const count = document.getElementById("game-count");
const search = document.getElementById("game-search");
const sentinel = document.getElementById("scroll-sentinel");
const exampleNotice = document.getElementById("example-notice");
const sortSelect = document.getElementById("game-sort");
const sortDirectionButton = document.getElementById("sort-direction");
const activeFilterCount = document.getElementById("active-filter-count");
const clearFiltersButton = document.getElementById("clear-filters");
const detailDialog = document.getElementById("game-detail");
const detailContent = document.getElementById("game-detail-content");
const detailCloseButton = document.getElementById("game-detail-close");
const appVersion = document.getElementById("app-version");

const filterSelects = {
  year: document.getElementById("filter-year"),
  source: document.getElementById("filter-source"),
  critic: document.getElementById("filter-critic"),
  added: document.getElementById("filter-added"),
  store: document.getElementById("filter-store"),
  status: document.getElementById("filter-status"),
  category: document.getElementById("filter-category"),
};

const PLACEHOLDER_THUMBNAIL = "../assets/thumbnail-placeholder.svg";
const GAMES_URL = "data/games.json";
const VERSION_URL = "api/version";
const BATCH_SIZE = 60;
const SEARCH_DEBOUNCE_MS = 100;

const EXAMPLE_GAMES = [
  {
    title: "Doom",
    year: 1993,
    criticScore: 86,
    added: "2023-01-15T10:00:00Z",
    sourceLibraries: ["Steam", "GOG"],
    storeLinks: [
      { name: "Steam", url: "https://store.steampowered.com/app/2280/" },
    ],
    completionStatus: "Played",
    categories: ["Action", "Shooter"],
    description:
      "The classic fast-paced demon-slaying shooter that defined the genre.",
  },
  {
    title: "Dune 2",
    year: 1992,
    criticScore: 91,
    added: "2023-02-20T14:30:00Z",
    sourceLibraries: ["GOG"],
    storeLinks: [
      { name: "GOG", url: "https://www.gog.com/en/game/dune_2" },
    ],
    completionStatus: "Completed",
    categories: ["Strategy"],
    description:
      "The seminal real-time strategy game of desert warfare and spice harvesting.",
  },
  {
    title: "Goblins 3",
    year: 1993,
    criticScore: 82,
    added: "2023-03-10T09:15:00Z",
    sourceLibraries: ["Steam"],
    storeLinks: [
      { name: "Steam", url: "https://store.steampowered.com/app/1272000/" },
    ],
    completionStatus: "On hold",
    categories: ["Adventure", "Puzzle"],
    description:
      "A humorous puzzle adventure following the goblin Blount on his quest.",
  },
];

let games = [];
let visibleGames = [];
let showingExamples = false;
let renderedCount = 0;
let observer = null;
let searchTimer = null;
let libraryUrl = new URL(GAMES_URL, document.baseURI).href;
let sortBy = "added";
let sortDirection = "desc";
let detailTrigger = null;

const collator = new Intl.Collator(undefined, {
  sensitivity: "base",
  numeric: true,
});

const STOP_WORDS = new Set([
  "a",
  "an",
  "the",
  "for",
  "and",
  "nor",
  "but",
  "or",
  "yet",
  "so",
]);

function normalizeSearchText(text) {
  return text.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, "");
}

function parseSearchQuery(rawQuery) {
  const trimmed = rawQuery.trim();
  if (trimmed.length >= 2 && trimmed.startsWith('"') && trimmed.endsWith('"')) {
    return normalizeSearchText(trimmed.slice(1, -1));
  }

  return (trimmed.match(/[\p{L}\p{N}]+/gu) ?? [])
    .map((word) => word.toLowerCase())
    .filter((word) => !STOP_WORDS.has(word))
    .join("");
}

function matchesQuery(title, searchTerm) {
  if (!searchTerm) {
    return true;
  }
  return normalizeSearchText(title).includes(searchTerm);
}

function stringList(value) {
  if (!Array.isArray(value)) {
    return [];
  }
  const seen = new Set();
  const result = [];
  for (const item of value) {
    if (typeof item !== "string") {
      continue;
    }
    const trimmed = item.trim();
    const key = trimmed.toLowerCase();
    if (trimmed && !seen.has(key)) {
      seen.add(key);
      result.push(trimmed);
    }
  }
  return result;
}

function storeLinks(game) {
  if (!Array.isArray(game.storeLinks)) {
    return [];
  }
  const links = [];
  for (const link of game.storeLinks) {
    if (!link || typeof link !== "object" || typeof link.url !== "string") {
      continue;
    }
    const url = link.url.trim();
    if (!url) {
      continue;
    }
    const name = typeof link.name === "string" ? link.name.trim() : "";
    links.push({ name, url });
  }
  return links;
}

function storeLinkLabel(link) {
  if (link.name) {
    return link.name;
  }
  try {
    return new URL(link.url).hostname.replace(/^www\./, "") || link.url;
  } catch {
    return link.url;
  }
}

function storeLinkLabels(game) {
  const seen = new Set();
  const labels = [];
  for (const link of storeLinks(game)) {
    const label = storeLinkLabel(link);
    const key = label.toLowerCase();
    if (label && !seen.has(key)) {
      seen.add(key);
      labels.push(label);
    }
  }
  return labels;
}

function criticScore(game) {
  return typeof game.criticScore === "number" &&
    Number.isFinite(game.criticScore)
    ? game.criticScore
    : null;
}

function addedYear(game) {
  if (typeof game.added !== "string") {
    return "";
  }
  const match = game.added.match(/^(\d{4})/);
  return match ? match[1] : "";
}

function resolveThumbnail(path) {
  const fallback = new URL(PLACEHOLDER_THUMBNAIL, libraryUrl).href;
  try {
    return new URL(path || PLACEHOLDER_THUMBNAIL, libraryUrl).href;
  } catch {
    return fallback;
  }
}

function createGameCard(game) {
  const card = document.createElement("li");
  card.className = "game-card";

  const trigger = document.createElement("button");
  trigger.type = "button";
  trigger.className = "game-card-trigger";
  trigger.setAttribute("aria-label", `View details for ${game.title}`);
  trigger.setAttribute("aria-haspopup", "dialog");
  trigger.addEventListener("click", () => openGameDetail(game, trigger));
  card.append(trigger);

  const thumbnail = document.createElement("img");
  thumbnail.className = "game-thumbnail";
  thumbnail.src = resolveThumbnail(game.thumbnail);
  thumbnail.alt = "";
  thumbnail.width = 300;
  thumbnail.height = 400;
  thumbnail.loading = "lazy";
  thumbnail.decoding = "async";
  thumbnail.addEventListener("error", () => {
    const placeholder = resolveThumbnail(PLACEHOLDER_THUMBNAIL);
    if (thumbnail.src !== placeholder) {
      thumbnail.src = placeholder;
    }
  });
  card.append(thumbnail);

  const overlay = document.createElement("div");
  overlay.className = "game-card-overlay";

  if (game.example) {
    const badge = document.createElement("span");
    badge.className = "game-badge";
    badge.textContent = "Example";
    overlay.append(badge);
  }

  const title = document.createElement("h3");
  title.textContent = game.title;
  overlay.append(title);

  const hasYear =
    game.year !== undefined && game.year !== null && game.year !== "";
  const score = criticScore(game);
  if (hasYear || score !== null) {
    const meta = document.createElement("p");
    meta.className = "game-meta";
    if (hasYear) {
      const year = document.createElement("span");
      year.className = "game-year";
      year.textContent = String(game.year);
      meta.append(year);
    }
    if (score !== null) {
      const critic = document.createElement("span");
      critic.className = "game-score";
      critic.textContent = `★ ${score}`;
      critic.setAttribute("aria-label", `Critic score ${score}`);
      critic.title = "Critic score";
      meta.append(critic);
    }
    overlay.append(meta);
  }

  const sourceLibraries = stringList(game.sourceLibraries);
  if (sourceLibraries.length > 0) {
    const sources = document.createElement("ul");
    sources.className = "game-sources";
    sources.setAttribute("aria-label", "Source libraries");
    for (const library of sourceLibraries) {
      const item = document.createElement("li");
      item.className = "game-source";
      item.textContent = library;
      sources.append(item);
    }
    overlay.append(sources);
  }

  card.append(overlay);
  return card;
}

function formatDateAdded(value) {
  if (typeof value !== "string" || !value.trim()) {
    return "";
  }
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return value.trim();
  }
  const datePart = new Intl.DateTimeFormat(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
    timeZone: "UTC",
  }).format(date);
  const timePart = new Intl.DateTimeFormat(undefined, {
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
    timeZone: "UTC",
  }).format(date);
  return `${datePart}, ${timePart} UTC`;
}

function createDetailChips(values) {
  const list = document.createElement("ul");
  list.className = "game-detail-chips";
  for (const value of values) {
    const item = document.createElement("li");
    item.className = "game-detail-chip";
    item.textContent = value;
    list.append(item);
  }
  return list;
}

function createDetailLinks(game) {
  const links = storeLinks(game);
  if (links.length === 0) {
    return "None";
  }
  const list = document.createElement("ul");
  list.className = "game-detail-links";
  for (const link of links) {
    let url;
    try {
      const parsed = new URL(link.url);
      if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
        continue;
      }
      url = parsed.href;
    } catch {
      continue;
    }
    const item = document.createElement("li");
    const anchor = document.createElement("a");
    anchor.className = "game-detail-link";
    anchor.href = url;
    anchor.textContent = storeLinkLabel(link);
    anchor.title = link.url;
    anchor.target = "_blank";
    anchor.rel = "noopener noreferrer";
    item.append(anchor);
    list.append(item);
  }
  return list.children.length > 0 ? list : "None";
}

function createDetailField(label, content) {
  const field = document.createElement("div");
  field.className = "game-detail-field";

  const term = document.createElement("dt");
  term.textContent = label;
  field.append(term);

  const description = document.createElement("dd");
  if (typeof content === "string") {
    description.textContent = content;
  } else {
    description.append(content);
  }
  field.append(description);
  return field;
}

function renderGameDetail(game) {
  detailContent.replaceChildren();

  const layout = document.createElement("div");
  layout.className = "game-detail-layout";

  const cover = document.createElement("figure");
  cover.className = "game-detail-cover";
  const thumbnail = document.createElement("img");
  thumbnail.className = "game-detail-thumbnail";
  thumbnail.src = resolveThumbnail(game.thumbnail);
  thumbnail.alt = "";
  thumbnail.width = 300;
  thumbnail.height = 400;
  thumbnail.addEventListener("error", () => {
    const placeholder = resolveThumbnail(PLACEHOLDER_THUMBNAIL);
    if (thumbnail.src !== placeholder) {
      thumbnail.src = placeholder;
    }
  });
  cover.append(thumbnail);
  layout.append(cover);

  const info = document.createElement("div");
  info.className = "game-detail-info";

  const header = document.createElement("header");
  header.className = "game-detail-header";
  if (game.example) {
    const badge = document.createElement("span");
    badge.className = "game-badge";
    badge.textContent = "Example";
    header.append(badge);
  }
  const title = document.createElement("h2");
  title.id = "game-detail-title";
  title.className = "game-detail-title";
  title.textContent = game.title;
  header.append(title);
  info.append(header);

  const descriptionText =
    typeof game.description === "string" ? game.description.trim() : "";
  const description = document.createElement("p");
  description.className = "game-detail-description";
  description.textContent = descriptionText || "No description available.";
  info.append(description);

  const metadata = document.createElement("dl");
  metadata.className = "game-detail-metadata";

  const hasYear =
    game.year !== undefined && game.year !== null && game.year !== "";
  metadata.append(
    createDetailField("Release year", hasYear ? String(game.year) : "Unknown")
  );

  const score = criticScore(game);
  metadata.append(
    createDetailField(
      "Critic score",
      score !== null ? `★ ${score} / 100` : "Not rated"
    )
  );

  const status =
    typeof game.completionStatus === "string"
      ? game.completionStatus.trim()
      : "";
  metadata.append(createDetailField("Completion status", status || "None"));

  const added = formatDateAdded(game.added);
  metadata.append(createDetailField("Date added", added || "Unknown"));

  const sourceLibraries = stringList(game.sourceLibraries);
  metadata.append(
    createDetailField(
      "Source libraries",
      sourceLibraries.length > 0
        ? createDetailChips(sourceLibraries)
        : "None"
    )
  );

  const categories = stringList(game.categories);
  metadata.append(
    createDetailField(
      "Categories",
      categories.length > 0 ? createDetailChips(categories) : "None"
    )
  );

  metadata.append(createDetailField("Store links", createDetailLinks(game)));
  info.append(metadata);
  layout.append(info);

  detailContent.append(layout);
}

function openGameDetail(game, trigger) {
  detailTrigger = trigger || null;
  renderGameDetail(game);
  if (typeof detailDialog.showModal === "function") {
    if (!detailDialog.open) {
      detailDialog.showModal();
    }
  } else {
    detailDialog.setAttribute("open", "");
  }
  document.body.classList.add("detail-open");
  detailCloseButton.focus();
}

function closeGameDetail() {
  if (typeof detailDialog.close === "function") {
    if (detailDialog.open) {
      detailDialog.close();
    }
  } else if (detailDialog.hasAttribute("open")) {
    detailDialog.removeAttribute("open");
    detailTrigger?.focus({ preventScroll: true });
    detailTrigger = null;
    document.body.classList.remove("detail-open");
  }
}

function formatAmount(amount) {
  return amount.toLocaleString();
}

function pluralizeGames(amount) {
  return `${formatAmount(amount)} ${amount === 1 ? "game" : "games"}`;
}

function describeGames(amount) {
  return showingExamples
    ? `${formatAmount(amount)} example ${amount === 1 ? "game" : "games"}`
    : pluralizeGames(amount);
}

function stopObserving() {
  if (observer) {
    observer.disconnect();
    observer = null;
  }
}

function appendNextBatch() {
  if (renderedCount >= visibleGames.length) {
    stopObserving();
    return;
  }

  const end = Math.min(renderedCount + BATCH_SIZE, visibleGames.length);
  const fragment = document.createDocumentFragment();
  for (let index = renderedCount; index < end; index += 1) {
    fragment.append(createGameCard(visibleGames[index]));
  }
  list.append(fragment);
  renderedCount = end;

  if (renderedCount >= visibleGames.length) {
    stopObserving();
  }
}

function startObserving() {
  if (renderedCount >= visibleGames.length) {
    return;
  }

  if (!("IntersectionObserver" in window)) {
    while (renderedCount < visibleGames.length) {
      appendNextBatch();
    }
    return;
  }

  observer = new IntersectionObserver(
    (entries) => {
      if (!entries.some((entry) => entry.isIntersecting)) {
        return;
      }
      appendNextBatch();
      if (renderedCount < visibleGames.length) {
        observer.unobserve(sentinel);
        observer.observe(sentinel);
      }
    },
    { rootMargin: "800px 0px" }
  );
  observer.observe(sentinel);
}

function populateFilter(select, options, anyLabel) {
  const previous = select.value;
  select.replaceChildren();

  const anyOption = document.createElement("option");
  anyOption.value = "";
  anyOption.textContent = anyLabel;
  select.append(anyOption);

  for (const option of options) {
    const element = document.createElement("option");
    element.value = option.value;
    element.textContent = option.label;
    select.append(element);
  }

  if (options.some((option) => option.value === previous)) {
    select.value = previous;
  }
}

function uniqueValues(values) {
  const seen = new Set();
  const result = [];
  for (const value of values) {
    if (value && !seen.has(value.toLowerCase())) {
      seen.add(value.toLowerCase());
      result.push(value);
    }
  }
  return result;
}

function populateFilterOptions() {
  const years = uniqueValues(
    games
      .map((game) =>
        typeof game.year === "number" && Number.isInteger(game.year)
          ? String(game.year)
          : ""
      )
      .filter(Boolean)
  ).sort((left, right) => Number(right) - Number(left));

  populateFilter(
    filterSelects.year,
    [
      ...years.map((year) => ({ value: year, label: year })),
      { value: "__none__", label: "Unknown year" },
    ],
    "Any release year"
  );

  const sources = uniqueValues(
    games.flatMap((game) => stringList(game.sourceLibraries))
  ).sort((left, right) => collator.compare(left, right));
  populateFilter(
    filterSelects.source,
    [
      ...sources.map((source) => ({ value: source, label: source })),
      { value: "__none__", label: "No source library" },
    ],
    "Any source library"
  );

  const addedYears = uniqueValues(
    games.map((game) => addedYear(game)).filter(Boolean)
  ).sort((left, right) => Number(right) - Number(left));
  populateFilter(
    filterSelects.added,
    [
      ...addedYears.map((year) => ({ value: year, label: year })),
      { value: "__none__", label: "Unknown date" },
    ],
    "Any date added"
  );

  const storeLinksValues = uniqueValues(
    games.flatMap((game) => storeLinkLabels(game))
  ).sort((left, right) => collator.compare(left, right));
  populateFilter(
    filterSelects.store,
    [
      ...storeLinksValues.map((store) => ({ value: store, label: store })),
      { value: "__none__", label: "No store link" },
    ],
    "Any store link"
  );

  const statuses = uniqueValues(
    games
      .map((game) =>
        typeof game.completionStatus === "string"
          ? game.completionStatus.trim()
          : ""
      )
      .filter(Boolean)
  ).sort((left, right) => collator.compare(left, right));
  populateFilter(
    filterSelects.status,
    [
      ...statuses.map((status) => ({ value: status, label: status })),
      { value: "__none__", label: "No status" },
    ],
    "Any completion status"
  );

  const categories = uniqueValues(
    games.flatMap((game) => stringList(game.categories))
  ).sort((left, right) => collator.compare(left, right));
  populateFilter(
    filterSelects.category,
    [
      ...categories.map((category) => ({
        value: category,
        label: category,
      })),
      { value: "__none__", label: "No category" },
    ],
    "Any category"
  );
}

function matchesOption(values, selected) {
  if (!selected) {
    return true;
  }
  if (selected === "__none__") {
    return values.length === 0;
  }
  return values.some((value) => value === selected);
}

function matchesCriticScore(score, selected) {
  if (!selected) {
    return true;
  }
  if (selected === "__none__") {
    return score === null;
  }
  if (score === null) {
    return false;
  }
  if (selected === "under60") {
    return score < 60;
  }
  return score >= Number(selected);
}

function passesFilters(game) {
  if (!matchesCriticScore(criticScore(game), filterSelects.critic.value)) {
    return false;
  }

  const yearValues =
    typeof game.year === "number" && Number.isInteger(game.year)
      ? [String(game.year)]
      : [];
  if (!matchesOption(yearValues, filterSelects.year.value)) {
    return false;
  }

  if (
    !matchesOption(
      stringList(game.sourceLibraries),
      filterSelects.source.value
    )
  ) {
    return false;
  }

  const added = addedYear(game);
  if (
    !matchesOption(added ? [added] : [], filterSelects.added.value)
  ) {
    return false;
  }

  if (
    !matchesOption(storeLinkLabels(game), filterSelects.store.value)
  ) {
    return false;
  }

  const status =
    typeof game.completionStatus === "string"
      ? game.completionStatus.trim()
      : "";
  if (
    !matchesOption(status ? [status] : [], filterSelects.status.value)
  ) {
    return false;
  }

  return matchesOption(
    stringList(game.categories),
    filterSelects.category.value
  );
}

function countActiveFilters() {
  return Object.values(filterSelects).filter((select) => select.value !== "")
    .length;
}

function updateFilterIndicators() {
  const activeCount = countActiveFilters();
  activeFilterCount.hidden = activeCount === 0;
  activeFilterCount.textContent = String(activeCount);
  clearFiltersButton.disabled = activeCount === 0;
}

function compareTitles(left, right) {
  return collator.compare(left.title || "", right.title || "");
}

function sortValue(game, field) {
  if (field === "title") {
    return game.title || "";
  }
  if (field === "year") {
    return typeof game.year === "number" && Number.isInteger(game.year)
      ? game.year
      : null;
  }
  if (field === "criticScore") {
    return criticScore(game);
  }
  if (field === "added") {
    return typeof game.added === "string" && game.added
      ? game.added
      : null;
  }
  return null;
}

function compareGames(left, right) {
  if (sortBy === "title") {
    const comparison = compareTitles(left, right);
    return sortDirection === "desc" ? -comparison : comparison;
  }

  const leftValue = sortValue(left, sortBy);
  const rightValue = sortValue(right, sortBy);
  const leftMissing = leftValue === null;
  const rightMissing = rightValue === null;

  if (leftMissing && rightMissing) {
    return compareTitles(left, right);
  }
  if (leftMissing) {
    return 1;
  }
  if (rightMissing) {
    return -1;
  }

  let comparison;
  if (sortBy === "added") {
    comparison =
      leftValue < rightValue ? -1 : leftValue > rightValue ? 1 : 0;
  } else if (leftValue === rightValue) {
    comparison = 0;
  } else {
    comparison = leftValue < rightValue ? -1 : 1;
  }

  if (comparison === 0) {
    return compareTitles(left, right);
  }
  return sortDirection === "desc" ? -comparison : comparison;
}

function render() {
  const searchTerm = parseSearchQuery(search.value);
  const activeFilters = countActiveFilters();
  const isFiltered = searchTerm !== "" || activeFilters > 0;
  visibleGames = games
    .filter(
      (game) =>
        matchesQuery(game.title, searchTerm) && passesFilters(game)
    )
    .sort(compareGames);
  renderedCount = 0;
  stopObserving();
  list.replaceChildren();

  exampleNotice.hidden = !showingExamples;

  if (isFiltered) {
    count.textContent = `${visibleGames.length} of ${describeGames(games.length)}`;
  } else {
    count.textContent = describeGames(games.length);
  }

  if (visibleGames.length === 0) {
    status.textContent = isFiltered
      ? "No games match your search or filters."
      : "Your library is empty.";
    return;
  }

  status.textContent = "";
  appendNextBatch();
  startObserving();
}

function setLibrary(loadedGames) {
  showingExamples = loadedGames.length === 0;
  if (showingExamples) {
    games = EXAMPLE_GAMES.map((game) => ({
      ...game,
      thumbnail: PLACEHOLDER_THUMBNAIL,
      example: true,
    }));
  } else {
    games = loadedGames;
  }

  populateFilterOptions();
  updateFilterIndicators();
  render();
  list.setAttribute("aria-busy", "false");
}

async function loadVersion() {
  try {
    const response = await fetch(VERSION_URL);
    if (!response.ok) {
      return;
    }
    const data = await response.json();
    if (!data || typeof data.version !== "string") {
      return;
    }
    const version = data.version.trim();
    if (!version) {
      return;
    }
    appVersion.textContent = `Version ${version}`;
    appVersion.hidden = false;
  } catch (error) {
    console.error("Failed to load Washabi version:", error);
  }
}

async function loadLibrary() {
  try {
    const response = await fetch(GAMES_URL);
    if (response.status === 404) {
      setLibrary([]);
      return;
    }
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }
    libraryUrl = response.url || libraryUrl;
    const data = await response.json();
    if (!data || !Array.isArray(data.games)) {
      throw new Error("Invalid game library");
    }
    setLibrary(data.games);
  } catch (error) {
    list.setAttribute("aria-busy", "false");
    status.textContent =
      "Could not load the game library. Check your connection and reload.";
    status.classList.add("error");
    console.error("Failed to load game library:", error);
  }
}

search.addEventListener("input", () => {
  window.clearTimeout(searchTimer);
  searchTimer = window.setTimeout(render, SEARCH_DEBOUNCE_MS);
});

for (const select of Object.values(filterSelects)) {
  select.addEventListener("change", () => {
    updateFilterIndicators();
    render();
  });
}

sortSelect.addEventListener("change", () => {
  sortBy = sortSelect.value;
  render();
});

sortDirectionButton.addEventListener("click", () => {
  sortDirection = sortDirection === "asc" ? "desc" : "asc";
  const ascending = sortDirection === "asc";
  sortDirectionButton.textContent = ascending ? "↑" : "↓";
  sortDirectionButton.setAttribute(
    "aria-label",
    ascending ? "Sort descending" : "Sort ascending"
  );
  sortDirectionButton.title = ascending ? "Sort descending" : "Sort ascending";
  render();
});

clearFiltersButton.addEventListener("click", () => {
  for (const select of Object.values(filterSelects)) {
    select.value = "";
  }
  updateFilterIndicators();
  render();
});

detailCloseButton.addEventListener("click", closeGameDetail);

detailDialog.addEventListener("click", (event) => {
  if (event.target === detailDialog) {
    closeGameDetail();
  }
});

detailDialog.addEventListener("close", () => {
  document.body.classList.remove("detail-open");
  if (detailTrigger && document.contains(detailTrigger)) {
    detailTrigger.focus({ preventScroll: true });
  }
  detailTrigger = null;
});

loadVersion();
loadLibrary();
