import functools
import http.server
import json
import subprocess
import threading
import unittest
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class LibraryTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        handler = functools.partial(
            http.server.SimpleHTTPRequestHandler, directory=str(ROOT)
        )
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        cls.base_url = f"http://127.0.0.1:{cls.server.server_address[1]}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def test_games_data_is_a_valid_library_when_present(self):
        if not (ROOT / "data" / "games.json").exists():
            self.skipTest("No synchronized game library in the repository")
        games = self.load_games()
        self.assertIsInstance(games, list)

        ids = [game.get("id") for game in games]
        self.assertTrue(all(isinstance(game_id, str) and game_id for game_id in ids))
        self.assertEqual(len(ids), len(set(ids)))

        titles = [game["title"] for game in games]
        self.assertEqual(titles, sorted(titles, key=str.casefold))

        for game in games:
            with self.subTest(game=game.get("title")):
                self.assertIsInstance(game.get("title"), str)
                self.assertTrue(game["title"].strip())
                for field in ("id", "description", "thumbnail"):
                    self.assertIsInstance(game.get(field), str)
                self.assertTrue(game["thumbnail"])
                self.assertTrue(
                    game.get("year") is None or isinstance(game.get("year"), int)
                )
                if "sourceLibraries" in game:
                    self.assertIsInstance(game["sourceLibraries"], list)
                    self.assertTrue(
                        all(
                            isinstance(library, str)
                            for library in game["sourceLibraries"]
                        )
                    )

    def test_local_thumbnails_are_served(self):
        if not (ROOT / "data" / "games.json").exists():
            self.skipTest("No synchronized game library in the repository")
        for game in self.load_games():
            thumbnail = game["thumbnail"]
            if thumbnail.startswith(("http://", "https://", "data:image/")):
                continue
            url = urllib.parse.urljoin(
                self.base_url + "/data/games.json", thumbnail
            )
            if not url.startswith(self.base_url + "/"):
                continue
            with self.subTest(thumbnail=thumbnail), self.urlopen(url) as response:
                self.assertEqual(response.status, 200)
                self.assertTrue(response.read())

    def test_index_page_is_served_without_authentication(self):
        with self.urlopen("/") as response:
            html = response.read().decode()
            self.assertEqual(response.status, 200)
        self.assertIn("Washabi", html)
        self.assertIn('id="game-search"', html)
        self.assertIn('id="scroll-sentinel"', html)
        self.assertIn('id="example-notice"', html)

    def test_search_ignores_punctuation_and_unquoted_stop_words(self):
        script = (ROOT / "app.js").read_text(encoding="utf-8")
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("Fuzzy search", html)
        self.assertIn("STOP_WORDS", script)
        for word in ("a", "an", "the", "for", "and", "nor", "but", "or", "yet", "so"):
            self.assertIn(f'"{word}"', script)
        self.assertIn("normalizeSearchText", script)
        self.assertIn('trimmed.startsWith(\'"\')', script)
        self.assertIn('trimmed.endsWith(\'"\')', script)
        self.assertIn(".includes(searchTerm)", script)

    def test_empty_library_shows_example_games_in_frontend(self):
        script = (ROOT / "app.js").read_text(encoding="utf-8")
        for title in ("Doom", "Dune 2", "Goblins 3"):
            self.assertIn(f'title: "{title}"', script)
        self.assertIn('badge.textContent = "Example"', script)
        self.assertIn("sourceLibraries", script)

    def test_overview_supports_metadata_filters_and_sorting(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        script = (ROOT / "app.js").read_text(encoding="utf-8")
        for element_id in (
            "filter-year",
            "filter-source",
            "filter-critic",
            "filter-added",
            "filter-store",
            "filter-status",
            "filter-category",
            "game-sort",
            "sort-direction",
            "clear-filters",
        ):
            self.assertIn(f'id="{element_id}"', html)
        for value in ("title", "year", "criticScore", "added"):
            self.assertIn(f'<option value="{value}"', html)
        for token in (
            "passesFilters",
            "compareGames",
            "criticScore",
            "completionStatus",
            "storeLinks",
            "categories",
            "matchesCriticScore",
        ):
            self.assertIn(token, script)
        self.assertIn("game-score", script)
        self.assertIn('let sortBy = "added";', script)
        self.assertIn('let sortDirection = "desc";', script)
        self.assertIn('<option value="added" selected>Date added</option>', html)
        self.assertIn('aria-label="Sort ascending"', html)

    def test_overview_cards_omit_descriptions(self):
        script = (ROOT / "app.js").read_text(encoding="utf-8")
        styles = (ROOT / "styles.css").read_text(encoding="utf-8")
        self.assertNotIn("game-description", script)
        self.assertNotIn("game-description", styles)
        self.assertIn("game-thumbnail", script)
        self.assertIn("game-meta", script)
        self.assertIn("game-sources", script)

    def test_overview_cards_use_thumbnail_overlay_and_responsive_density(self):
        script = (ROOT / "app.js").read_text(encoding="utf-8")
        styles = (ROOT / "styles.css").read_text(encoding="utf-8")
        self.assertIn('overlay.className = "game-card-overlay"', script)
        self.assertNotIn("game-card-body", script)
        self.assertIn("aspect-ratio: 3 / 4;", styles)
        self.assertIn(".game-card-overlay", styles)
        self.assertIn("inset: auto 0 0;", styles)
        self.assertIn("background: rgba(7, 8, 12, 0.8);", styles)
        self.assertIn("width: min(1740px, 100% - 2rem);", styles)
        self.assertIn("minmax(160px, 1fr)", styles)
        self.assertIn("minmax(140px, 1fr)", styles)

    def test_clicking_a_game_opens_detail_view_with_all_metadata(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        script = (ROOT / "app.js").read_text(encoding="utf-8")
        styles = (ROOT / "styles.css").read_text(encoding="utf-8")
        self.assertIn('<dialog', html)
        for element_id in (
            "game-detail",
            "game-detail-close",
            "game-detail-content",
        ):
            self.assertIn(f'id="{element_id}"', html)
        self.assertIn('aria-labelledby="game-detail-title"', html)
        for token in (
            "openGameDetail",
            "renderGameDetail",
            "closeGameDetail",
            "game-card-trigger",
            "showModal",
            "game-detail-title",
            "game-detail-description",
            "game.description",
            "game.completionStatus",
            "stringList(game.categories)",
            "createDetailLinks",
            "storeLinks(game)",
            "Release year",
            "Critic score",
            "Completion status",
            "Date added",
            "Source libraries",
            "Categories",
            "Store links",
            "View details for",
            'aria-haspopup", "dialog"',
            "detailTrigger.focus",
            "event.target === detailDialog",
        ):
            self.assertIn(token, script)
        for token in (
            ".game-card-trigger",
            ".game-detail",
            ".game-detail-layout",
            ".game-detail-metadata",
            ".game-detail-close",
            "grid-template-columns: 1fr;",
        ):
            self.assertIn(token, styles)

    def test_library_data_is_not_part_of_repository(self):
        ignore = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
        self.assertIn("data/games.json", ignore)
        self.assertIn("data/thumbnails/", ignore)
        if (ROOT / ".git").exists():
            tracked = subprocess.run(
                ["git", "ls-files", "data"],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=True,
            ).stdout.splitlines()
            self.assertNotIn("data/games.json", tracked)
            self.assertFalse(any(line.startswith("data/thumbnails/") for line in tracked))

    def test_release_version_is_subtle_and_visible_without_scrolling(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        script = (ROOT / "app.js").read_text(encoding="utf-8")
        styles = (ROOT / "styles.css").read_text(encoding="utf-8")
        self.assertIn('id="app-version"', html)
        self.assertIn('class="app-version"', html)
        self.assertIn('const VERSION_URL = "api/version";', script)
        self.assertIn("loadVersion()", script)
        self.assertIn("`Version ${version}`", script)
        self.assertIn(".app-version", styles)
        self.assertIn("opacity: 0.65;", styles)
        version_rule = styles.split(".app-version {", 1)[1].split("}", 1)[0]
        self.assertIn("position: fixed;", version_rule)
        self.assertIn("bottom: max(0.75rem, env(safe-area-inset-bottom));", version_rule)
        self.assertIn("right: max(0.75rem, env(safe-area-inset-right));", version_rule)
        self.assertIn("pointer-events: none;", version_rule)

    def test_static_assets_are_served(self):
        for path in (
            "/styles.css",
            "/app.js",
            "/assets/logo.svg",
            "/assets/thumbnail-placeholder.svg",
        ):
            with self.subTest(path=path), self.urlopen(path) as response:
                self.assertEqual(response.status, 200)

    def load_games(self):
        with self.urlopen("/data/games.json") as response:
            return json.load(response)["games"]

    def urlopen(self, path):
        return urllib.request.urlopen(path if path.startswith("http") else self.base_url + path)


if __name__ == "__main__":
    unittest.main()
