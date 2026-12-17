import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import sync_playnite  # noqa: E402


class SyncPlayniteTestCase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.work = Path(self.temp_dir.name)
        self.output = self.work / "data" / "games.json"
        self.output.parent.mkdir(parents=True)

    def write_source(self, data):
        path = self.work / "playnite.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def write_output(self, data):
        self.output.write_text(json.dumps(data), encoding="utf-8")

    def read_output(self):
        return json.loads(self.output.read_text(encoding="utf-8"))

    def test_adds_updates_and_removes_games_from_playnite(self):
        self.write_output(
            {
                "games": [
                    {
                        "id": "doom",
                        "title": "Doom",
                        "genre": "Old genre",
                        "year": 1990,
                        "description": "Old description",
                    },
                    {
                        "id": "dune-2",
                        "title": "Dune 2",
                        "genre": "Real-time strategy",
                        "year": 1992,
                        "description": "Old",
                    },
                    {
                        "id": "goblins-3",
                        "title": "Goblins 3",
                        "genre": "Adventure",
                        "year": 1993,
                        "description": "Old",
                    },
                ]
            }
        )
        source = self.write_source(
            {
                "games": [
                    {
                        "Name": "Doom",
                        "Description": "<p>The <b>classic</b> shooter &amp; more</p>",
                        "Genres": ["Action", "First-person shooter"],
                        "ReleaseDate": "1993-12-10",
                    },
                    {
                        "name": "Half-Life",
                        "Description": None,
                        "genres": [{"Name": "Shooter"}],
                        "releaseDate": {"Year": 1998, "Month": 11, "Day": 19},
                    },
                    {
                        "Name": "Pokémon Red",
                        "Description": "Catch 'em all",
                        "Genre": "Adventure, RPG",
                        "ReleaseYear": 1996,
                    },
                ]
            }
        )

        result = sync_playnite.sync(source, self.output)

        self.assertEqual(
            self.read_output(),
            {
                "games": [
                    {
                        "id": "doom",
                        "title": "Doom",
                        "genre": "Action, First-person shooter",
                        "year": 1993,
                        "description": "The classic shooter & more",
                        "thumbnail": "../assets/thumbnail-placeholder.svg",
                    },
                    {
                        "id": "half-life",
                        "title": "Half-Life",
                        "genre": "Shooter",
                        "year": 1998,
                        "description": "",
                        "thumbnail": "../assets/thumbnail-placeholder.svg",
                    },
                    {
                        "id": "pokemon-red",
                        "title": "Pokémon Red",
                        "genre": "Adventure, RPG",
                        "year": 1996,
                        "description": "Catch 'em all",
                        "thumbnail": "../assets/thumbnail-placeholder.svg",
                    },
                ]
            },
        )
        self.assertEqual(result["added"], ["Half-Life", "Pokémon Red"])
        self.assertEqual(result["updated"], ["Doom"])
        self.assertEqual(result["removed"], ["Dune 2", "Goblins 3"])
        self.assertEqual(result["total"], 3)

    def test_accepts_bare_array_with_lowercase_fields(self):
        source = self.write_source(
            [
                {
                    "name": "Dune 2",
                    "description": "Spice",
                    "genre": ["Strategy", "Strategy"],
                    "release_date": "1992-12",
                }
            ]
        )

        result = sync_playnite.sync(source, self.output)

        self.assertEqual(
            self.read_output()["games"],
            [
                {
                    "id": "dune-2",
                    "title": "Dune 2",
                    "genre": "Strategy",
                    "year": 1992,
                    "description": "Spice",
                    "thumbnail": "../assets/thumbnail-placeholder.svg",
                }
            ],
        )
        self.assertEqual(result["added"], ["Dune 2"])

    def test_duplicate_titles_receive_unique_slug_suffixes(self):
        source = self.write_source(
            {
                "games": [
                    {"Name": "Doom", "Description": "First"},
                    {"Name": "Doom", "Description": "Second"},
                ]
            }
        )

        sync_playnite.sync(source, self.output)

        games = self.read_output()["games"]
        self.assertEqual([game["id"] for game in games], ["doom", "doom-2"])

    def test_invalid_input_does_not_modify_existing_library(self):
        existing = {
            "games": [
                {
                    "id": "doom",
                    "title": "Doom",
                    "genre": "Shooter",
                    "year": 1993,
                    "description": "Keep me",
                }
            ]
        }
        self.write_output(existing)

        source = self.write_source({"games": [{"Description": "No title"}]})
        with self.assertRaises(ValueError):
            sync_playnite.sync(source, self.output)
        self.assertEqual(self.read_output(), existing)

        source.write_text("{ not json", encoding="utf-8")
        with self.assertRaises(ValueError):
            sync_playnite.sync(source, self.output)
        self.assertEqual(self.read_output(), existing)

    def test_copies_thumbnails_and_removes_stale_ones(self):
        export_dir = self.work / "export"
        thumbnails = export_dir / "thumbnails"
        thumbnails.mkdir(parents=True)
        cover = thumbnails / "doom-cover.png"
        cover.write_bytes(b"fake-png-bytes")
        source = export_dir / "playnite.json"
        source.write_text(
            json.dumps(
                {
                    "games": [
                        {
                            "Name": "Doom",
                            "Description": "Rip and tear.",
                            "Thumbnail": "thumbnails/doom-cover.png",
                        }
                    ]
                }
            ),
            encoding="utf-8",
        )
        old_thumbnails = self.output.parent / "thumbnails"
        old_thumbnails.mkdir()
        (old_thumbnails / "stale.png").write_bytes(b"stale")

        sync_playnite.sync(source, self.output)

        self.assertEqual(
            self.read_output()["games"][0]["thumbnail"], "thumbnails/doom.png"
        )
        self.assertEqual(
            (self.output.parent / "thumbnails" / "doom.png").read_bytes(),
            b"fake-png-bytes",
        )
        self.assertFalse((old_thumbnails / "stale.png").exists())

    def test_supports_remote_thumbnails_and_placeholder_fallback(self):
        source = self.write_source(
            {
                "games": [
                    {
                        "Name": "Doom",
                        "Description": "Rip and tear.",
                        "Thumbnail": "https://cdn.example.com/doom.jpg",
                    },
                    {
                        "Name": "Dune 2",
                        "Description": "Spice.",
                        "Thumbnail": "thumbnails/missing.png",
                    },
                ]
            }
        )

        sync_playnite.sync(source, self.output)

        games = {game["title"]: game for game in self.read_output()["games"]}
        self.assertEqual(
            games["Doom"]["thumbnail"], "https://cdn.example.com/doom.jpg"
        )
        self.assertEqual(
            games["Dune 2"]["thumbnail"], "../assets/thumbnail-placeholder.svg"
        )
        self.assertFalse((self.output.parent / "thumbnails" / "doom.jpg").exists())

    def test_cli_syncs_and_reports_changes(self):
        source = self.write_source(
            {
                "games": [
                    {
                        "Name": "Doom",
                        "Description": "Rip and tear.",
                        "Genres": ["Shooter"],
                        "ReleaseDate": "1993-12-10",
                    }
                ]
            }
        )
        command = [
            sys.executable,
            str(ROOT / "scripts" / "sync_playnite.py"),
            str(source),
            "--output",
            str(self.output),
        ]

        first = subprocess.run(command, capture_output=True, text=True, check=False)
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertIn("Added: Doom", first.stdout)
        self.assertIn("Synchronized 1 games", first.stdout)

        second = subprocess.run(command, capture_output=True, text=True, check=False)
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertIn("Library is already up to date.", second.stdout)


if __name__ == "__main__":
    unittest.main()
