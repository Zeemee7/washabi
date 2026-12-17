import functools
import http.server
import json
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXPECTED_GAMES = ["Doom", "Dune 2", "Goblins 3"]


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

    def test_games_data_contains_required_games(self):
        with self.urlopen("/data/games.json") as response:
            data = json.load(response)
        titles = [game["title"] for game in data["games"]]
        self.assertEqual(titles, EXPECTED_GAMES)

    def test_every_game_has_required_metadata(self):
        with self.urlopen("/data/games.json") as response:
            data = json.load(response)
        for game in data["games"]:
            for field in ("id", "title", "genre", "year", "description", "thumbnail"):
                self.assertTrue(game.get(field), f"{game.get('title')} missing {field}")
            thumbnail_path = "/data/" + game["thumbnail"]
            with self.subTest(thumbnail=thumbnail_path), self.urlopen(thumbnail_path) as response:
                self.assertEqual(response.status, 200)
                self.assertTrue(response.read())

    def test_index_page_is_served_without_authentication(self):
        with self.urlopen("/") as response:
            html = response.read().decode()
            self.assertEqual(response.status, 200)
        self.assertIn("washabi", html)
        self.assertIn('id="game-search"', html)

    def test_static_assets_are_served(self):
        for path in (
            "/styles.css",
            "/app.js",
            "/assets/logo.svg",
            "/assets/thumbnail-placeholder.svg",
        ):
            with self.subTest(path=path), self.urlopen(path) as response:
                self.assertEqual(response.status, 200)

    def urlopen(self, path):
        import urllib.request

        return urllib.request.urlopen(self.base_url + path)


if __name__ == "__main__":
    unittest.main()
