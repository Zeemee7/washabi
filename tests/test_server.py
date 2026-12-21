import json
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import server  # noqa: E402

TOKEN = "test-sync-token"
RELEASE_VERSION = "20261218.230055.0.0"


class WashabiServerTestCase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.data_dir = Path(self.temp_dir.name) / "data"
        self.httpd = server.create_server(
            host="127.0.0.1",
            port=0,
            site_root=ROOT,
            data_dir=self.data_dir,
            sync_token=TOKEN,
            version=RELEASE_VERSION,
        )
        self.base_url = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self._stop_server)

    def _stop_server(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=5)

    def request(self, path, method="GET", data=None, headers=None):
        request = urllib.request.Request(
            self.base_url + path, data=data, method=method, headers=headers or {}
        )
        try:
            with urllib.request.urlopen(request) as response:
                return response.status, response.read()
        except urllib.error.HTTPError as error:
            return error.code, error.read()

    def auth_headers(self, token=TOKEN):
        headers = {}
        if token is not None:
            headers["Authorization"] = f"Bearer {token}"
        return headers

    def sync_headers(
        self,
        token=TOKEN,
        api_version=server.SYNC_API_VERSION,
        content_type=None,
    ):
        headers = self.auth_headers(token)
        if content_type is not None:
            headers["Content-Type"] = content_type
        if api_version is not None:
            headers[server.SYNC_API_VERSION_HEADER] = str(api_version)
        return headers

    def get_library_identities(self, token=TOKEN):
        return self.request(
            "/api/sync/library", headers=self.sync_headers(token)
        )

    def add_json(self, payload, token=TOKEN, api_version=server.SYNC_API_VERSION):
        return self.request(
            "/api/sync/games",
            method="POST",
            data=json.dumps(payload).encode("utf-8"),
            headers=self.sync_headers(
                token, api_version=api_version, content_type="application/json"
            ),
        )

    def reconcile(self, payload, token=TOKEN, api_version=server.SYNC_API_VERSION):
        return self.request(
            "/api/sync/reconcile",
            method="POST",
            data=json.dumps(payload).encode("utf-8"),
            headers=self.sync_headers(
                token, api_version=api_version, content_type="application/json"
            ),
        )

    def add_zip(self, files, token=TOKEN):
        archive_path = Path(self.temp_dir.name) / "upload.zip"
        with zipfile.ZipFile(archive_path, "w") as archive:
            for name, content in files.items():
                archive.writestr(name, content)
        return self.request(
            "/api/sync/games",
            method="POST",
            data=archive_path.read_bytes(),
            headers=self.sync_headers(token, content_type="application/zip"),
        )

    def multipart_body(self, export, thumbnails=()):
        boundary = "----washabi-test-boundary"
        parts = []
        export_bytes = json.dumps(export).encode("utf-8")
        parts.append(
            (
                f"--{boundary}\r\n"
                'Content-Disposition: form-data; name="export"; '
                'filename="playnite-export.json"\r\n'
                "Content-Type: application/json\r\n\r\n"
            ).encode("utf-8")
            + export_bytes
            + b"\r\n"
        )
        for name, content in thumbnails:
            parts.append(
                (
                    f"--{boundary}\r\n"
                    f'Content-Disposition: form-data; name="thumbnails"; '
                    f'filename="{name}"\r\n'
                    "Content-Type: application/octet-stream\r\n\r\n"
                ).encode("utf-8")
                + content
                + b"\r\n"
            )
        parts.append(f"--{boundary}--\r\n".encode("utf-8"))
        return b"".join(parts), f"multipart/form-data; boundary={boundary}"

    def test_serves_frontend_and_health_without_authentication(self):
        status, body = self.request("/")
        self.assertEqual(status, 200)
        self.assertIn(b"Washabi", body)

        status, body = self.request("/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(
            json.loads(body),
            {"status": "ok", "syncApiVersion": server.SYNC_API_VERSION},
        )

        status, body = self.request("/api/version")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body), {"version": RELEASE_VERSION})

        status, _ = self.request("/scripts/server.py")
        self.assertEqual(status, 404)

    def test_missing_library_returns_not_found(self):
        status, body = self.request("/data/games.json")
        self.assertEqual(status, 404)
        self.assertIn("error", json.loads(body))

        status, body = self.get_library_identities()
        self.assertEqual(status, 200)
        self.assertEqual(
            json.loads(body),
            {"syncApiVersion": server.SYNC_API_VERSION, "games": []},
        )

    def test_sync_endpoints_require_bearer_token(self):
        payload = {"games": [{"Name": "Doom"}]}
        status, _ = self.get_library_identities(token=None)
        self.assertEqual(status, 401)
        status, _ = self.get_library_identities(token="wrong")
        self.assertEqual(status, 401)

        status, body = self.add_json(payload, token=None)
        self.assertEqual(status, 401)
        self.assertIn("Unauthorized", body.decode("utf-8"))
        status, _ = self.add_json(payload, token="wrong")
        self.assertEqual(status, 401)

        status, _ = self.reconcile(payload, token=None)
        self.assertEqual(status, 401)
        status, _ = self.reconcile(payload, token="wrong")
        self.assertEqual(status, 401)

    def test_sync_is_disabled_without_configured_token(self):
        httpd = server.create_server(
            host="127.0.0.1",
            port=0,
            site_root=ROOT,
            data_dir=self.data_dir,
            sync_token=None,
        )
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        try:
            url = f"http://127.0.0.1:{httpd.server_address[1]}/api/sync/games"
            request = urllib.request.Request(
                url,
                data=json.dumps({"games": []}).encode("utf-8"),
                method="POST",
                headers={"Content-Type": "application/json"},
            )
            with self.assertRaises(urllib.error.HTTPError) as context:
                urllib.request.urlopen(request)
            self.assertEqual(context.exception.code, 503)

            library_url = (
                f"http://127.0.0.1:{httpd.server_address[1]}/api/sync/library"
            )
            with self.assertRaises(urllib.error.HTTPError) as context:
                urllib.request.urlopen(library_url)
            self.assertEqual(context.exception.code, 503)
        finally:
            httpd.shutdown()
            httpd.server_close()
            thread.join(timeout=5)

    def test_json_add_updates_served_library_and_exposes_identities(self):
        status, body = self.add_json(
            {
                "games": [
                    {
                        "Id": "guid-doom",
                        "Name": "Doom",
                        "Description": "<p>Rip and tear.</p>",
                        "Genres": ["Shooter"],
                        "ReleaseDate": "1993-12-10",
                    }
                ]
            }
        )
        self.assertEqual(status, 200, body)
        result = json.loads(body)
        self.assertEqual(result["added"], ["Doom"])
        self.assertEqual(result["skipped"], [])
        self.assertEqual(result["total"], 1)

        status, library_body = self.request("/data/games.json")
        self.assertEqual(status, 200)
        games = json.loads(library_body)["games"]
        self.assertEqual(games[0]["title"], "Doom")
        self.assertEqual(games[0]["description"], "Rip and tear.")
        self.assertEqual(games[0]["playniteId"], "guid-doom")

        status, identities_body = self.get_library_identities()
        self.assertEqual(status, 200)
        identities = json.loads(identities_body)["games"]
        self.assertEqual(len(identities), 1)
        identity = identities[0]
        self.assertEqual(identity["id"], "doom")
        self.assertEqual(identity["title"], "Doom")
        self.assertEqual(identity["playniteId"], "guid-doom")
        self.assertRegex(identity["metadataHash"], r"^[0-9a-f]{64}$")
        self.assertFalse(identity["missingMetadata"])
        self.assertEqual(games[0]["year"], 1993)
        self.assertEqual(games[0]["sourceLibraries"], [])

    def test_incremental_add_updates_changed_and_reconcile_removes_absent(self):
        status, body = self.add_json(
            {
                "games": [
                    {
                        "Id": "guid-doom",
                        "Name": "Doom",
                        "Description": "Original description",
                        "ReleaseDate": "1993-12-10",
                        "SourceLibraries": ["Steam"],
                    }
                ]
            }
        )
        self.assertEqual(status, 200, body)
        original_hash = json.loads(
            self.get_library_identities()[1]
        )["games"][0]["metadataHash"]

        status, body = self.add_json(
            {
                "games": [
                    {
                        "Id": "guid-doom",
                        "Name": "Doom",
                        "Description": "Changed description",
                        "ReleaseDate": "1993-12-10",
                        "SourceLibraries": ["Steam", "GOG"],
                    },
                    {"Id": "guid-dune", "Name": "Dune 2", "Description": "Spice"},
                ]
            }
        )
        self.assertEqual(status, 200, body)
        result = json.loads(body)
        self.assertEqual(result["added"], ["Dune 2"])
        self.assertEqual(result["updated"], ["Doom"])
        self.assertEqual(result["skipped"], [])
        self.assertEqual(result["total"], 2)

        library = json.loads(self.request("/data/games.json")[1])["games"]
        by_id = {game["id"]: game for game in library}
        self.assertEqual(by_id["doom"]["description"], "Changed description")
        self.assertEqual(by_id["doom"]["sourceLibraries"], ["GOG", "Steam"])
        self.assertEqual(by_id["dune-2"]["playniteId"], "guid-dune")
        new_hash = json.loads(
            self.get_library_identities()[1]
        )["games"][0]["metadataHash"]
        self.assertNotEqual(original_hash, new_hash)

        status, body = self.add_json(
            {
                "games": [
                    {
                        "Id": "guid-doom",
                        "Name": "Doom",
                        "Description": "Changed description",
                        "ReleaseDate": "1993-12-10",
                        "SourceLibraries": ["Steam", "GOG"],
                    }
                ]
            }
        )
        self.assertEqual(status, 200, body)
        self.assertEqual(json.loads(body)["skipped"], ["Doom"])

        status, body = self.reconcile(
            {"games": [{"Id": "guid-dune", "Name": "Dune 2"}]}
        )
        self.assertEqual(status, 200, body)
        result = json.loads(body)
        self.assertEqual(result["removed"], ["Doom"])
        self.assertEqual(result["total"], 1)
        library = json.loads(self.request("/data/games.json")[1])["games"]
        self.assertEqual([game["title"] for game in library], ["Dune 2"])

    def test_extended_metadata_is_stored_and_served(self):
        status, body = self.add_json(
            {
                "games": [
                    {
                        "Id": "guid-doom",
                        "Name": "Doom",
                        "Description": "Rip and tear.",
                        "ReleaseDate": "1993-12-10",
                        "SourceLibraries": ["Steam"],
                        "CriticScore": 86,
                        "Added": "2026-12-18T23:00:55Z",
                        "StoreLinks": [
                            {
                                "Name": "Steam",
                                "Url": "https://store.steampowered.com/app/2280/",
                            }
                        ],
                        "CompletionStatus": "Completed",
                        "Categories": ["Action", "Shooter"],
                    }
                ]
            }
        )
        self.assertEqual(status, 200, body)
        game = json.loads(self.request("/data/games.json")[1])["games"][0]
        self.assertEqual(game["criticScore"], 86)
        self.assertEqual(game["added"], "2026-12-18T23:00:55Z")
        self.assertEqual(
            game["storeLinks"],
            [
                {
                    "name": "Steam",
                    "url": "https://store.steampowered.com/app/2280/",
                }
            ],
        )
        self.assertEqual(game["completionStatus"], "Completed")
        self.assertEqual(game["categories"], ["Action", "Shooter"])

    def test_legacy_game_with_missing_metadata_is_reported_and_updated(self):
        library_path = self.data_dir / "games.json"
        library_path.parent.mkdir(parents=True, exist_ok=True)
        library_path.write_text(
            json.dumps(
                {
                    "games": [
                        {
                            "id": "doom",
                            "title": "Doom",
                            "year": 1993,
                            "thumbnail": "../assets/thumbnail-placeholder.svg",
                            "playniteId": "guid-doom",
                        }
                    ]
                }
            ),
            encoding="utf-8",
        )
        status, body = self.get_library_identities()
        self.assertEqual(status, 200)
        identity = json.loads(body)["games"][0]
        self.assertTrue(identity["missingMetadata"])
        self.assertIsNone(identity["metadataHash"])

        status, body = self.add_json(
            {
                "games": [
                    {
                        "Id": "guid-doom",
                        "Name": "Doom",
                        "Description": "Rip and tear.",
                        "ReleaseYear": 1993,
                        "SourceLibraries": ["Steam"],
                    }
                ]
            }
        )
        self.assertEqual(status, 200, body)
        self.assertEqual(json.loads(body)["updated"], ["Doom"])
        game = json.loads(self.request("/data/games.json")[1])["games"][0]
        self.assertEqual(game["description"], "Rip and tear.")
        self.assertEqual(game["sourceLibraries"], ["Steam"])
        status, body = self.get_library_identities()
        identity = json.loads(body)["games"][0]
        self.assertFalse(identity["missingMetadata"])
        self.assertRegex(identity["metadataHash"], r"^[0-9a-f]{64}$")

    def test_plugin_supplied_metadata_hash_is_used_for_change_detection(self):
        metadata_hash = "a" * 64
        status, body = self.add_json(
            {
                "games": [
                    {
                        "Id": "guid-doom",
                        "Name": "Doom",
                        "Description": "Rip and tear.",
                        "SourceLibraries": ["Steam"],
                        "MetadataHash": metadata_hash,
                    }
                ]
            }
        )
        self.assertEqual(status, 200, body)
        identity = json.loads(self.get_library_identities()[1])["games"][0]
        self.assertEqual(identity["metadataHash"], metadata_hash)

        status, body = self.add_json(
            {
                "games": [
                    {
                        "Id": "guid-doom",
                        "Name": "Doom",
                        "Description": "Rip and tear.",
                        "SourceLibraries": ["Steam"],
                        "MetadataHash": metadata_hash,
                    }
                ]
            }
        )
        self.assertEqual(status, 200, body)
        self.assertEqual(json.loads(body)["skipped"], ["Doom"])

        changed_hash = "b" * 64
        status, body = self.add_json(
            {
                "games": [
                    {
                        "Id": "guid-doom",
                        "Name": "Doom",
                        "Description": "Updated description.",
                        "SourceLibraries": ["Steam"],
                        "MetadataHash": changed_hash,
                    }
                ]
            }
        )
        self.assertEqual(status, 200, body)
        self.assertEqual(json.loads(body)["updated"], ["Doom"])
        identity = json.loads(self.get_library_identities()[1])["games"][0]
        self.assertEqual(identity["metadataHash"], changed_hash)

    def test_hidden_games_are_not_added_and_are_removed_on_reconcile(self):
        status, body = self.add_json(
            {
                "games": [
                    {
                        "Id": "guid-visible",
                        "Name": "Visible",
                        "Hidden": False,
                    },
                    {
                        "Id": "guid-hidden",
                        "Name": "Hidden",
                        "Hidden": True,
                    },
                ]
            }
        )
        self.assertEqual(status, 200, body)
        library = json.loads(self.request("/data/games.json")[1])["games"]
        self.assertEqual([game["title"] for game in library], ["Visible"])

        status, body = self.reconcile(
            {
                "games": [
                    {"Id": "guid-visible", "Name": "Visible"},
                    {"Id": "guid-hidden", "Name": "Hidden", "Hidden": True},
                ]
            }
        )
        self.assertEqual(status, 200, body)
        self.assertEqual(json.loads(body), {"removed": [], "total": 1})

        status, body = self.add_json(
            {"games": [{"Id": "guid-visible", "Name": "Visible"}]}
        )
        self.assertEqual(status, 200, body)
        status, body = self.reconcile(
            {"games": [{"Id": "guid-visible", "Name": "Visible", "Hidden": True}]}
        )
        self.assertEqual(status, 200, body)
        self.assertEqual(json.loads(body)["removed"], ["Visible"])

    def test_zip_add_stores_thumbnails_and_reconcile_removes_stale_ones(self):
        status, body = self.add_zip(
            {
                "playnite-export.json": json.dumps(
                    {
                        "games": [
                            {
                                "Id": "guid-doom",
                                "Name": "Doom",
                                "Thumbnail": "thumbnails/cover.png",
                            }
                        ]
                    }
                ),
                "thumbnails/cover.png": b"fake-cover",
            }
        )
        self.assertEqual(status, 200, body)

        status, thumbnail = self.request("/data/thumbnails/doom.png")
        self.assertEqual(status, 200)
        self.assertEqual(thumbnail, b"fake-cover")

        status, body = self.add_zip(
            {
                "playnite-export.json": json.dumps(
                    {"games": [{"Id": "guid-dune", "Name": "Dune 2"}]}
                )
            }
        )
        self.assertEqual(status, 200, body)
        self.assertEqual(self.request("/data/thumbnails/doom.png")[0], 200)

        status, body = self.reconcile(
            {"games": [{"Id": "guid-dune", "Name": "Dune 2"}]}
        )
        self.assertEqual(status, 200, body)
        self.assertEqual(self.request("/data/thumbnails/doom.png")[0], 404)
        library = json.loads(self.request("/data/games.json")[1])["games"]
        self.assertEqual([game["title"] for game in library], ["Dune 2"])

    def test_resumable_batches_keep_already_transferred_games(self):
        status, body = self.add_json(
            {"games": [{"Id": "guid-doom", "Name": "Doom"}]}
        )
        self.assertEqual(status, 200, body)

        # A later run after cancellation sees Doom and only uploads Dune 2.
        status, body = self.add_json(
            {
                "games": [
                    {"Id": "guid-doom", "Name": "Doom"},
                    {"Id": "guid-dune", "Name": "Dune 2"},
                ]
            }
        )
        self.assertEqual(status, 200, body)
        result = json.loads(body)
        self.assertEqual(result["added"], ["Dune 2"])
        self.assertEqual(result["skipped"], ["Doom"])
        self.assertEqual(result["total"], 2)

        status, body = self.reconcile(
            {
                "games": [
                    {"Id": "guid-doom", "Name": "Doom"},
                    {"Id": "guid-dune", "Name": "Dune 2"},
                ]
            }
        )
        self.assertEqual(status, 200, body)
        self.assertEqual(json.loads(body), {"removed": [], "total": 2})

    def test_multipart_add_accepts_export_and_thumbnail(self):
        body, content_type = self.multipart_body(
            {
                "games": [
                    {
                        "Id": "guid-goblins",
                        "Name": "Goblins 3",
                        "Thumbnail": "thumbnails/goblins.jpg",
                    }
                ]
            },
            thumbnails=[("goblins.jpg", b"jpeg-bytes")],
        )
        status, response_body = self.request(
            "/api/sync/games",
            method="POST",
            data=body,
            headers=self.sync_headers(content_type=content_type),
        )
        self.assertEqual(status, 200, response_body)
        self.assertEqual(
            self.request("/data/thumbnails/goblins-3.jpg")[1], b"jpeg-bytes"
        )

    def test_invalid_add_and_reconcile_keep_existing_library(self):
        status, _ = self.add_json({"games": [{"Name": "Doom"}]})
        self.assertEqual(status, 200)
        original = self.request("/data/games.json")[1]

        status, body = self.add_json(
            {"games": [{"Description": "No title"}]}
        )
        self.assertEqual(status, 400)
        self.assertIn("game has no title", json.loads(body)["error"])
        self.assertEqual(self.request("/data/games.json")[1], original)

        status, body = self.add_json({"games": "invalid"})
        self.assertEqual(status, 400)
        self.assertEqual(self.request("/data/games.json")[1], original)

        status, body = self.reconcile(
            {"games": [{"Description": "No id or title"}]}
        )
        self.assertEqual(status, 400)
        self.assertEqual(self.request("/data/games.json")[1], original)

    def test_rejects_path_traversal_and_unexpected_archive_files(self):
        status, body = self.add_zip(
            {
                "playnite-export.json": json.dumps({"games": []}),
                "../evil.txt": "nope",
            }
        )
        self.assertEqual(status, 400)
        self.assertIn("Unexpected file in archive", json.loads(body)["error"])

        status, body = self.add_zip(
            {"playnite-export.json": b"{not-json"}
        )
        self.assertEqual(status, 400)

        status, _ = self.request(
            "/api/sync/games",
            method="POST",
            data=b"{}",
            headers=self.sync_headers(content_type="text/plain"),
        )
        self.assertEqual(status, 415)

        status, _ = self.request(
            "/api/sync/reconcile",
            method="POST",
            data=b"{}",
            headers=self.sync_headers(content_type="application/zip"),
        )
        self.assertEqual(status, 415)

    def test_incompatible_sync_api_version_is_rejected_without_writes(self):
        status, body = self.add_json(
            {"games": [{"Id": "guid-doom", "Name": "Doom"}]}
        )
        self.assertEqual(status, 200, body)
        original = self.request("/data/games.json")[1]

        for api_version in (None, server.SYNC_API_VERSION + 1):
            with self.subTest(api_version=api_version):
                status, body = self.add_json(
                    {"games": [{"Id": "guid-dune", "Name": "Dune 2"}]},
                    api_version=api_version,
                )
                self.assertEqual(status, 426, body)
                payload = json.loads(body)
                self.assertEqual(
                    payload["syncApiVersion"], server.SYNC_API_VERSION
                )
                self.assertIn("sync API version", payload["error"])
                self.assertEqual(self.request("/data/games.json")[1], original)

                status, body = self.reconcile(
                    {"games": []},
                    api_version=api_version,
                )
                self.assertEqual(status, 426, body)
                self.assertEqual(self.request("/data/games.json")[1], original)

        status, body = self.get_library_identities()
        self.assertEqual(status, 200)
        library = json.loads(body)
        self.assertEqual(library["syncApiVersion"], server.SYNC_API_VERSION)
        self.assertEqual(
            [game["title"] for game in library["games"]], ["Doom"]
        )


if __name__ == "__main__":
    unittest.main()
