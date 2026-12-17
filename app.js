const list = document.getElementById("game-list");
const status = document.getElementById("status");
const count = document.getElementById("game-count");
const search = document.getElementById("game-search");

let games = [];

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

function createGameCard(game) {
  const card = document.createElement("li");
  card.className = "game-card";

  const title = document.createElement("h3");
  title.textContent = game.title;
  card.append(title);

  const metaParts = [game.genre, game.year].filter(
    (value) => value !== undefined && value !== null && value !== ""
  );
  if (metaParts.length > 0) {
    const meta = document.createElement("p");
    meta.className = "game-meta";
    meta.textContent = metaParts.join(" · ");
    card.append(meta);
  }

  if (game.description) {
    const description = document.createElement("p");
    description.className = "game-description";
    description.textContent = game.description;
    card.append(description);
  }

  return card;
}

function pluralizeGames(amount) {
  return `${amount} ${amount === 1 ? "game" : "games"}`;
}

function render() {
  const query = search.value;
  const visibleGames = games.filter((game) => matchesQuery(game.title, query));
  const isFiltered = normalize(query) !== "";

  list.replaceChildren(...visibleGames.map(createGameCard));

  if (isFiltered) {
    count.textContent = `${visibleGames.length} of ${pluralizeGames(games.length)}`;
  } else {
    count.textContent = pluralizeGames(games.length);
  }

  if (visibleGames.length === 0) {
    status.textContent = "No matches. Try fewer characters.";
  } else {
    status.textContent = "";
  }
}

async function loadLibrary() {
  try {
    const response = await fetch("data/games.json");
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }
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

search.addEventListener("input", render);

loadLibrary();
