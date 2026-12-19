const list = document.getElementById("game-list");
const status = document.getElementById("status");
const count = document.getElementById("game-count");
const search = document.getElementById("game-search");
const sentinel = document.getElementById("scroll-sentinel");
const exampleNotice = document.getElementById("example-notice");

const PLACEHOLDER_THUMBNAIL = "../assets/thumbnail-placeholder.svg";
const GAMES_URL = "data/games.json";
const BATCH_SIZE = 60;
const SEARCH_DEBOUNCE_MS = 100;

const EXAMPLE_GAMES = [
  {
    title: "Doom",
    year: 1993,
    sourceLibraries: ["Steam", "GOG"],
    description:
      "The classic fast-paced demon-slaying shooter that defined the genre.",
  },
  {
    title: "Dune 2",
    year: 1992,
    sourceLibraries: ["GOG"],
    description:
      "The seminal real-time strategy game of desert warfare and spice harvesting.",
  },
  {
    title: "Goblins 3",
    year: 1993,
    sourceLibraries: ["Steam"],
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

  const body = document.createElement("div");
  body.className = "game-card-body";

  if (game.example) {
    const badge = document.createElement("span");
    badge.className = "game-badge";
    badge.textContent = "Example";
    body.append(badge);
  }

  const title = document.createElement("h3");
  title.textContent = game.title;
  body.append(title);

  if (game.year !== undefined && game.year !== null && game.year !== "") {
    const meta = document.createElement("p");
    meta.className = "game-meta";
    meta.textContent = String(game.year);
    body.append(meta);
  }

  const sourceLibraries = Array.isArray(game.sourceLibraries)
    ? game.sourceLibraries.filter(
        (value) => typeof value === "string" && value.trim()
      )
    : [];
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
    body.append(sources);
  }

  if (game.description) {
    const description = document.createElement("p");
    description.className = "game-description";
    description.textContent = game.description;
    body.append(description);
  }

  card.append(body);
  return card;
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

function render() {
  const searchTerm = parseSearchQuery(search.value);
  const isFiltered = searchTerm !== "";
  visibleGames = games.filter((game) => matchesQuery(game.title, searchTerm));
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
      ? "No games match your search."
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

  render();
  list.setAttribute("aria-busy", "false");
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
    status.textContent = "Could not load the game library. Check your connection and reload.";
    status.classList.add("error");
    console.error("Failed to load game library:", error);
  }
}

search.addEventListener("input", () => {
  window.clearTimeout(searchTimer);
  searchTimer = window.setTimeout(render, SEARCH_DEBOUNCE_MS);
});

loadLibrary();
