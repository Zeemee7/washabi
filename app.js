const list = document.getElementById("game-list");
const status = document.getElementById("status");
const count = document.getElementById("game-count");
const search = document.getElementById("game-search");
const sentinel = document.getElementById("scroll-sentinel");

const PLACEHOLDER_THUMBNAIL = "../assets/thumbnail-placeholder.svg";
const GAMES_URL = "data/games.json";
const BATCH_SIZE = 60;
const SEARCH_DEBOUNCE_MS = 100;

let games = [];
let visibleGames = [];
let renderedCount = 0;
let observer = null;
let searchTimer = null;
let libraryUrl = new URL(GAMES_URL, document.baseURI).href;

function normalize(text) {
  return text.toLowerCase().replace(/\s+/g, "");
}

function matchesQuery(title, query) {
  const needle = normalize(query);
  if (!needle) {
    return true;
  }

  // Fuzzy match: every character of the query appears in the title in order.
  let index = 0;
  for (const character of normalize(title)) {
    if (character === needle[index]) {
      index += 1;
      if (index === needle.length) {
        return true;
      }
    }
  }
  return false;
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

  const title = document.createElement("h3");
  title.textContent = game.title;
  body.append(title);

  const metaParts = [game.genre, game.year].filter(
    (value) => value !== undefined && value !== null && value !== ""
  );
  if (metaParts.length > 0) {
    const meta = document.createElement("p");
    meta.className = "game-meta";
    meta.textContent = metaParts.join(" · ");
    body.append(meta);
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
  const query = search.value;
  const isFiltered = normalize(query) !== "";
  visibleGames = games.filter((game) => matchesQuery(game.title, query));
  renderedCount = 0;
  stopObserving();
  list.replaceChildren();

  if (isFiltered) {
    count.textContent = `${visibleGames.length} of ${pluralizeGames(games.length)}`;
  } else {
    count.textContent = pluralizeGames(games.length);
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

async function loadLibrary() {
  try {
    const response = await fetch(GAMES_URL);
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }
    libraryUrl = response.url || libraryUrl;
    ({ games } = await response.json());

    render();
    list.setAttribute("aria-busy", "false");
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
