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

    def write_source(self, data, name="playnite.json"):
        path = self.work / name
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def write_output(self, data):
        self.output.write_text(json.dumps(data), encoding="utf-8")

    def read_output(self):
        return json.loads(self.output.read_text(encoding="utf-8"))

    def assert_game_fields(self, game, expected):
        actual = {
            key: value
            for key, value in game.items()
            if key != "metadataHash"
        }
        self.assertEqual(actual, expected)
        self.assertRegex(game["metadataHash"], r"^[0-9a-f]{64}$")

    def test_adds_updates_removes_and_takes_release_year_and_sources(self):
        self.write_output(
            {
                "games": [
                    {
                        "id": "doom",
                        "title": "Doom",
                        "description": "Old description",
                        "year": 1990,
                        "thumbnail": "../assets/thumbnail-placeholder.svg",
                        "playniteId": None,
                    },
                    {
                        "id": "dune-2",
                        "title": "Dune 2",
                        "description": "Old",
                        "year": 1992,
                        "thumbnail": "../assets/thumbnail-placeholder.svg",
                        "playniteId": None,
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
                        "ReleaseDate": "1993-12-10",
                        "SourceLibraries": ["GOG", "Steam", "steam"],
                    },
                    {
                        "name": "Half-Life",
                        "Description": None,
                        "releaseDate": {"Year": 1998, "Month": 11, "Day": 19},
                        "Source": "Steam",
                    },
                    {
                        "Name": "Pokémon Red",
                        "Description": "Catch 'em all",
                        "Genre": "Adventure, RPG",
                        "ReleaseYear": 1996,
                        "Sources": [{"Name": "GOG"}],
                    },
                ]
            }
        )

        result = sync_playnite.sync(source, self.output)

        games = {game["title"]: game for game in self.read_output()["games"]}
        self.assertEqual(list(games), ["Doom", "Half-Life", "Pokémon Red"])
        self.assert_game_fields(
            games["Doom"],
            {
                "id": "doom",
                "title": "Doom",
                "description": "The classic shooter & more",
                "year": 1993,
                "sourceLibraries": ["GOG", "Steam"],
                "criticScore": None,
                "added": None,
                "storeLinks": [],
                "completionStatus": None,
                "categories": [],
                "thumbnail": "../assets/thumbnail-placeholder.svg",
                "playniteId": None,
            },
        )
        self.assert_game_fields(
            games["Half-Life"],
            {
                "id": "half-life",
                "title": "Half-Life",
                "description": "",
                "year": 1998,
                "sourceLibraries": ["Steam"],
                "criticScore": None,
                "added": None,
                "storeLinks": [],
                "completionStatus": None,
                "categories": [],
                "thumbnail": "../assets/thumbnail-placeholder.svg",
                "playniteId": None,
            },
        )
        self.assert_game_fields(
            games["Pokémon Red"],
            {
                "id": "pokemon-red",
                "title": "Pokémon Red",
                "description": "Catch 'em all",
                "year": 1996,
                "sourceLibraries": ["GOG"],
                "criticScore": None,
                "added": None,
                "storeLinks": [],
                "completionStatus": None,
                "categories": [],
                "thumbnail": "../assets/thumbnail-placeholder.svg",
                "playniteId": None,
            },
        )
        self.assertEqual(result["added"], ["Half-Life", "Pokémon Red"])
        self.assertEqual(result["updated"], ["Doom"])
        self.assertEqual(result["skipped"], [])
        self.assertEqual(result["removed"], ["Dune 2"])
        self.assertEqual(result["total"], 3)

    def test_matches_existing_games_by_playnite_id_across_renames(self):
        self.write_output(
            {
                "games": [
                    {
                        "id": "old-title",
                        "title": "Old Title",
                        "description": "Existing",
                        "year": 2000,
                        "sourceLibraries": ["Steam"],
                        "thumbnail": "../assets/thumbnail-placeholder.svg",
                        "playniteId": "11111111-1111-1111-1111-111111111111",
                    }
                ]
            }
        )
        source = self.write_source(
            {
                "games": [
                    {
                        "Id": "11111111-1111-1111-1111-111111111111",
                        "Name": "New Title",
                        "Description": "Changed",
                        "ReleaseYear": 2001,
                        "SourceLibraries": ["Steam", "Epic"],
                    }
                ]
            }
        )

        result = sync_playnite.sync(source, self.output)

        self.assertEqual(result["added"], [])
        self.assertEqual(result["updated"], ["New Title"])
        self.assertEqual(result["removed"], [])
        self.assertEqual(result["skipped"], [])
        games = self.read_output()["games"]
        self.assertEqual(len(games), 1)
        self.assertEqual(games[0]["id"], "old-title")
        self.assertEqual(games[0]["title"], "New Title")
        self.assertEqual(games[0]["description"], "Changed")
        self.assertEqual(games[0]["year"], 2001)
        self.assertEqual(games[0]["sourceLibraries"], ["Epic", "Steam"])

    def test_unchanged_existing_game_is_skipped(self):
        source = self.write_source(
            {
                "games": [
                    {
                        "Id": "id-doom",
                        "Name": "Doom",
                        "Description": "Rip and tear.",
                        "ReleaseYear": 1993,
                        "SourceLibraries": ["Steam"],
                    }
                ]
            }
        )
        first = sync_playnite.sync(source, self.output)
        self.assertEqual(first["added"], ["Doom"])

        second = sync_playnite.sync(source, self.output)
        self.assertEqual(second["added"], [])
        self.assertEqual(second["updated"], [])
        self.assertEqual(second["skipped"], ["Doom"])

    def test_missing_required_metadata_or_changed_source_triggers_update(self):
        self.write_output(
            {
                "games": [
                    {
                        "id": "doom",
                        "title": "Doom",
                        "year": 1993,
                        "thumbnail": "../assets/thumbnail-placeholder.svg",
                    }
                ]
            }
        )
        source = self.write_source(
            {
                "games": [
                    {
                        "Name": "Doom",
                        "Description": "Rip and tear.",
                        "ReleaseYear": 1993,
                        "SourceLibraries": ["Steam"],
                    }
                ]
            }
        )
        result = sync_playnite.sync(source, self.output)
        self.assertEqual(result["updated"], ["Doom"])
        game = self.read_output()["games"][0]
        self.assertEqual(game["description"], "Rip and tear.")
        self.assertEqual(game["sourceLibraries"], ["Steam"])

        updated_source = self.write_source(
            {
                "games": [
                    {
                        "Name": "Doom",
                        "Description": "Rip and tear.",
                        "ReleaseYear": 1993,
                        "SourceLibraries": ["Steam", "GOG"],
                    }
                ]
            },
            "updated.json",
        )
        result = sync_playnite.sync(updated_source, self.output)
        self.assertEqual(result["updated"], ["Doom"])
        game = self.read_output()["games"][0]
        self.assertEqual(game["sourceLibraries"], ["GOG", "Steam"])

    def test_different_playnite_ids_with_same_title_are_distinct(self):
        self.write_output(
            {
                "games": [
                    {
                        "id": "doom",
                        "title": "Doom",
                        "description": "",
                        "year": None,
                        "sourceLibraries": [],
                        "thumbnail": "../assets/thumbnail-placeholder.svg",
                        "playniteId": "old-id",
                    }
                ]
            }
        )
        source = self.write_source(
            {"games": [{"Id": "new-id", "Name": "Doom"}]}
        )

        result = sync_playnite.sync(source, self.output)

        self.assertEqual(result["removed"], ["Doom"])
        self.assertEqual(result["added"], ["Doom"])
        games = self.read_output()["games"]
        self.assertEqual(games[0]["id"], "doom")
        self.assertEqual(games[0]["playniteId"], "new-id")

    def test_accepts_bare_array_with_lowercase_fields(self):
        source = self.write_source(
            [
                {
                    "name": "Dune 2",
                    "description": "Spice",
                    "release_date": "1992-12",
                    "source_libraries": ["GOG", "gog"],
                }
            ]
        )

        result = sync_playnite.sync(source, self.output)

        game = self.read_output()["games"][0]
        self.assert_game_fields(
            game,
            {
                "id": "dune-2",
                "title": "Dune 2",
                "description": "Spice",
                "year": 1992,
                "sourceLibraries": ["GOG"],
                "criticScore": None,
                "added": None,
                "storeLinks": [],
                "completionStatus": None,
                "categories": [],
                "thumbnail": "../assets/thumbnail-placeholder.svg",
                "playniteId": None,
            },
        )
        self.assertEqual(result["added"], ["Dune 2"])

    def test_hidden_games_are_not_added_and_are_removed(self):
        self.write_output(
            {
                "games": [
                    {
                        "id": "hidden-game",
                        "title": "Hidden Game",
                        "description": "",
                        "year": None,
                        "sourceLibraries": ["Steam"],
                        "thumbnail": "../assets/thumbnail-placeholder.svg",
                    }
                ]
            }
        )
        source = self.write_source(
            {
                "games": [
                    {"Id": "id-doom", "Name": "Doom", "Hidden": False},
                    {
                        "Id": "id-secret",
                        "Name": "Secret",
                        "Hidden": True,
                    },
                ]
            }
        )

        result = sync_playnite.sync(source, self.output)

        self.assertEqual(result["added"], ["Doom"])
        self.assertEqual(result["removed"], ["Hidden Game"])
        titles = [game["title"] for game in self.read_output()["games"]]
        self.assertEqual(titles, ["Doom"])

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

    def test_add_games_is_incremental_idempotent_and_resumable(self):
        first_batch = self.write_source(
            {
                "games": [
                    {
                        "Id": "id-doom",
                        "Name": "Doom",
                        "Description": "Rip and tear.",
                        "SourceLibraries": ["Steam"],
                    }
                ]
            },
            "batch-1.json",
        )
        second_batch = self.write_source(
            {
                "games": [
                    {
                        "Id": "id-doom",
                        "Name": "Doom",
                        "Description": "Rip and tear.",
                        "SourceLibraries": ["Steam"],
                    },
                    {
                        "Id": "id-dune",
                        "Name": "Dune 2",
                        "Description": "Spice.",
                    },
                ]
            },
            "batch-2.json",
        )

        first = sync_playnite.add_games(first_batch, self.output)
        self.assertEqual(first["added"], ["Doom"])
        self.assertEqual(first["updated"], [])
        self.assertEqual(first["total"], 1)

        # Simulates a cancelled sync followed by a later run: Doom is
        # already persisted and is not required to be transferred again.
        second = sync_playnite.add_games(second_batch, self.output)
        self.assertEqual(second["added"], ["Dune 2"])
        self.assertEqual(second["updated"], [])
        self.assertEqual(second["skipped"], ["Doom"])
        self.assertEqual(second["total"], 2)

        game = {
            game["id"]: game for game in self.read_output()["games"]
        }["doom"]
        self.assertEqual(game["description"], "Rip and tear.")
        self.assertEqual(game["sourceLibraries"], ["Steam"])

        changed_batch = self.write_source(
            {
                "games": [
                    {
                        "Id": "id-doom",
                        "Name": "Doom",
                        "Description": "Changed description.",
                        "SourceLibraries": ["Steam", "GOG"],
                    }
                ]
            },
            "batch-3.json",
        )
        third = sync_playnite.add_games(changed_batch, self.output)
        self.assertEqual(third["added"], [])
        self.assertEqual(third["updated"], ["Doom"])
        self.assertEqual(third["skipped"], [])
        self.assertEqual(third["total"], 2)
        game = {
            game["id"]: game for game in self.read_output()["games"]
        }["doom"]
        self.assertEqual(game["description"], "Changed description.")
        self.assertEqual(game["sourceLibraries"], ["GOG", "Steam"])

        identity_source = self.write_source(
            {
                "games": [
                    {"Id": "id-doom", "Name": "Doom"},
                    {"Id": "id-dune", "Name": "Dune 2"},
                ]
            },
            "identities.json",
        )
        reconciled = sync_playnite.reconcile_library(
            identity_source, self.output
        )
        self.assertEqual(reconciled["removed"], [])
        self.assertEqual(reconciled["total"], 2)

        only_doom = self.write_source(
            {"games": [{"Id": "id-doom", "Name": "Doom"}]},
            "only-doom.json",
        )
        removed = sync_playnite.reconcile_library(only_doom, self.output)
        self.assertEqual(removed["removed"], ["Dune 2"])
        self.assertEqual(
            [game["id"] for game in self.read_output()["games"]], ["doom"]
        )

    def test_invalid_input_does_not_modify_existing_library(self):
        existing = {
            "games": [
                {
                    "id": "doom",
                    "title": "Doom",
                    "description": "Keep me",
                    "year": 1993,
                    "sourceLibraries": ["Steam"],
                    "thumbnail": "../assets/thumbnail-placeholder.svg",
                    "playniteId": None,
                }
            ]
        }
        self.write_output(existing)

        source = self.write_source({"games": [{"Description": "No title"}]})
        with self.assertRaises(ValueError):
            sync_playnite.sync(source, self.output)
        self.assertEqual(self.read_output(), existing)
        with self.assertRaises(ValueError):
            sync_playnite.add_games(source, self.output)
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
                            "Id": "id-doom",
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

    def test_updated_thumbnail_replaces_and_prunes_old_file(self):
        export_dir = self.work / "export"
        thumbnails = export_dir / "thumbnails"
        thumbnails.mkdir(parents=True)
        (thumbnails / "doom.jpg").write_bytes(b"first-cover")
        source = export_dir / "playnite.json"
        source.write_text(
            json.dumps(
                {
                    "games": [
                        {
                            "Id": "id-doom",
                            "Name": "Doom",
                            "Thumbnail": "thumbnails/doom.jpg",
                        }
                    ]
                }
            ),
            encoding="utf-8",
        )
        sync_playnite.add_games(source, self.output)
        first = self.read_output()["games"][0]["metadataHash"]
        self.assertEqual(
            (self.output.parent / "thumbnails" / "doom.jpg").read_bytes(),
            b"first-cover",
        )

        (thumbnails / "doom.png").write_bytes(b"second-cover")
        source.write_text(
            json.dumps(
                {
                    "games": [
                        {
                            "Id": "id-doom",
                            "Name": "Doom",
                            "Thumbnail": "thumbnails/doom.png",
                        }
                    ]
                }
            ),
            encoding="utf-8",
        )
        result = sync_playnite.add_games(source, self.output)
        self.assertEqual(result["updated"], ["Doom"])
        game = self.read_output()["games"][0]
        self.assertNotEqual(game["metadataHash"], first)
        self.assertEqual(game["thumbnail"], "thumbnails/doom.png")
        self.assertEqual(
            (self.output.parent / "thumbnails" / "doom.png").read_bytes(),
            b"second-cover",
        )
        self.assertFalse((self.output.parent / "thumbnails" / "doom.jpg").exists())

    def test_incremental_add_copies_only_new_thumbnails(self):
        export_dir = self.work / "export"
        thumbnails = export_dir / "thumbnails"
        thumbnails.mkdir(parents=True)
        (thumbnails / "doom.png").write_bytes(b"doom-cover")
        source = export_dir / "playnite-export.json"
        source.write_text(
            json.dumps(
                {
                    "games": [
                        {
                            "Id": "id-doom",
                            "Name": "Doom",
                            "Thumbnail": "thumbnails/doom.png",
                        }
                    ]
                }
            ),
            encoding="utf-8",
        )

        sync_playnite.add_games(source, self.output)
        self.assertEqual(
            (self.output.parent / "thumbnails" / "doom.png").read_bytes(),
            b"doom-cover",
        )

        (self.output.parent / "thumbnails" / "keep-me.png").write_bytes(b"x")
        reconcile_source = self.write_source(
            {"games": [{"Id": "id-doom", "Name": "Doom"}]},
            "reconcile.json",
        )
        sync_playnite.reconcile_library(reconcile_source, self.output)
        self.assertTrue(
            (self.output.parent / "thumbnails" / "doom.png").exists()
        )
        self.assertFalse(
            (self.output.parent / "thumbnails" / "keep-me.png").exists()
        )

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

    def test_maps_critic_score_added_links_status_and_categories(self):
        source = self.write_source(
            {
                "games": [
                    {
                        "Id": "guid-doom",
                        "Name": "Doom",
                        "Description": "Rip and tear.",
                        "ReleaseDate": "1993-12-10",
                        "SourceLibraries": ["Steam", "GOG"],
                        "CriticScore": 86,
                        "Added": "2026-12-18T23:00:55+02:00",
                        "StoreLinks": [
                            {
                                "Url": "https://store.steampowered.com/app/2280/",
                                "Name": "Steam",
                            },
                            {
                                "url": "https://www.gog.com/en/game/doom",
                                "name": "GOG",
                            },
                            {
                                "url": "https://store.steampowered.com/app/2280/",
                                "name": "Steam",
                            },
                        ],
                        "CompletionStatus": {"Name": "Completed"},
                        "Categories": ["Shooter", "Action", "shooter"],
                    }
                ]
            }
        )

        sync_playnite.sync(source, self.output)

        game = self.read_output()["games"][0]
        self.assertEqual(game["criticScore"], 86)
        self.assertEqual(game["added"], "2026-12-18T21:00:55Z")
        self.assertEqual(
            game["storeLinks"],
            [
                {
                    "name": "GOG",
                    "url": "https://www.gog.com/en/game/doom",
                },
                {
                    "name": "Steam",
                    "url": "https://store.steampowered.com/app/2280/",
                },
            ],
        )
        self.assertEqual(game["completionStatus"], "Completed")
        self.assertEqual(game["categories"], ["Action", "Shooter"])

        updated = self.write_source(
            {
                "games": [
                    {
                        "Id": "guid-doom",
                        "Name": "Doom",
                        "Description": "Rip and tear.",
                        "ReleaseDate": "1993-12-10",
                        "SourceLibraries": ["Steam", "GOG"],
                        "CriticScore": 86,
                        "Added": "2026-12-18T23:00:55+02:00",
                        "StoreLinks": [
                            {
                                "Url": "https://store.steampowered.com/app/2280/",
                                "Name": "Steam",
                            },
                            {
                                "url": "https://www.gog.com/en/game/doom",
                                "name": "GOG",
                            },
                        ],
                        "CompletionStatus": "Completed",
                        "Categories": ["Action", "Shooter"],
                    }
                ]
            },
            "unchanged.json",
        )
        result = sync_playnite.sync(updated, self.output)
        self.assertEqual(result["updated"], [])
        self.assertEqual(result["skipped"], ["Doom"])

    def test_legacy_game_without_extended_metadata_is_updated(self):
        self.write_output(
            {
                "games": [
                    {
                        "id": "doom",
                        "title": "Doom",
                        "description": "Rip and tear.",
                        "year": 1993,
                        "sourceLibraries": ["Steam"],
                        "thumbnail": "../assets/thumbnail-placeholder.svg",
                        "playniteId": "guid-doom",
                        "metadataHash": "a" * 64,
                    }
                ]
            }
        )
        source = self.write_source(
            {
                "games": [
                    {
                        "Id": "guid-doom",
                        "Name": "Doom",
                        "Description": "Rip and tear.",
                        "ReleaseYear": 1993,
                        "SourceLibraries": ["Steam"],
                        "CriticScore": 86,
                        "Categories": ["Shooter"],
                    }
                ]
            }
        )

        result = sync_playnite.sync(source, self.output)

        self.assertEqual(result["updated"], ["Doom"])
        game = self.read_output()["games"][0]
        self.assertEqual(game["criticScore"], 86)
        self.assertEqual(game["categories"], ["Shooter"])

    def test_cli_syncs_and_reports_changes(self):
        source = self.write_source(
            {
                "games": [
                    {
                        "Name": "Doom",
                        "Description": "Rip and tear.",
                        "ReleaseDate": "1993-12-10",
                        "SourceLibraries": ["Steam"],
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

        source.write_text(
            json.dumps(
                {
                    "games": [
                        {
                            "Name": "Doom",
                            "Description": "Rip and tear!",
                            "ReleaseDate": "1993-12-10",
                            "SourceLibraries": ["Steam"],
                        }
                    ]
                }
            ),
            encoding="utf-8",
        )
        third = subprocess.run(command, capture_output=True, text=True, check=False)
        self.assertEqual(third.returncode, 0, third.stderr)
        self.assertIn("Updated: Doom", third.stdout)


if __name__ == "__main__":
    unittest.main()
