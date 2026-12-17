const list = document.getElementById("game-list");
const status = document.getElementById("status");
const count = document.getElementById("game-count");

function createGameCard(game) {
  const card = document.createElement("li");
  card.className = "game-card";

  const title = document.createElement("h3");
  title.textContent = game.title;

  const meta = document.createElement("p");
  meta.className = "game-meta";
  meta.textContent = `${game.genre} · ${game.year}`;

  const description = document.createElement("p");
  description.className = "game-description";
  description.textContent = game.description;

  card.append(title, meta, description);
  return card;
}

async function loadLibrary() {
  try {
    const response = await fetch("data/games.json");
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }
    const { games } = await response.json();

    list.replaceChildren(...games.map(createGameCard));
    list.setAttribute("aria-busy", "false");
    count.textContent = `${games.length} ${games.length === 1 ? "game" : "games"}`;
  } catch (error) {
    list.setAttribute("aria-busy", "false");
    status.textContent = "Could not load the game library. Please try again later.";
    status.classList.add("error");
    console.error("Failed to load game library:", error);
  }
}

loadLibrary();
