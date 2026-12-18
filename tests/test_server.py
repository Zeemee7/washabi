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

    def sync_json(self, payload, token=TOKEN):
        headers = {"Content-Type": "application/json"}
        if token is not None:
            headers["Authorization"] = f"Bearer {token}"
        return self.request(
            "/api/sync",
            method="POST",
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
        )

    def sync_zip(self, files, token=TOKEN, extra_games=None):
        archive_path = Path(self.temp_dir.name) / "upload.zip"
        with zipfile.ZipFile(archive_path, "w") as archive:
            for name, content in files.items():
                archive.writestr(name, content)
        headers = {"Content-Type": "application/zip"}
        if token is not None:
            headers["Authorization"] = f"Bearer {token}"
        status, body = self.request(
            "/api/sync",
            method="POST",
            data=archive_path.read_bytes(),
            headers=headers,
        )
        return status, body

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
        self.assertIn(b"washabi", body)

        status, body = self.request("/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body), {"status": "ok"})

        status, _ = self.request("/scripts/server.py")
        self.assertEqual(status, 404)

    def test_missing_library_returns_not_found(self):
        status, body = self.request("/data/games.json")
        self.assertEqual(status, 404)
        self.assertIn("error", json.loads(body))

    def test_sync_requires_bearer_token(self):
        payload = {"games": [{"Name": "Doom"}]}
        status, body = self.sync_json(payload, token=None)
        self.assertEqual(status, 401)
        self.assertIn("Unauthorized", body.decode("utf-8"))

        status, _ = self.sync_json(payload, token="wrong")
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
            url = f"http://127.0.0.1:{httpd.server_address[1]}/api/sync"
            request = urllib.request.Request(
                url,
                data=json.dumps({"games": []}).encode("utf-8"),
                method="POST",
                headers={"Content-Type": "application/json"},
            )
            with self.assertRaises(urllib.error.HTTPError) as context:
                urllib.request.urlopen(request)
            self.assertEqual(context.exception.code, 503)
        finally:
            httpd.shutdown()
            httpd.server_close()
            thread.join(timeout=5)

    def test_json_sync_updates_served_library(self):
        status, body = self.sync_json(
            {
                "games": [
                    {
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
        self.assertEqual(result["total"], 1)

        status, library_body = self.request("/data/games.json")
        self.assertEqual(status, 200)
        games = json.loads(library_body)["games"]
        self.assertEqual(games[0]["title"], "Doom")
        self.assertEqual(games[0]["description"], "Rip and tear.")

    def test_zip_sync_stores_thumbnails_and_removes_stale_ones(self):
        status, body = self.sync_zip(
            {
                "playnite-export.json": json.dumps(
                    {
                        "games": [
                            {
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

        status, body = self.sync_zip(
            {
                "playnite-export.json": json.dumps(
                    {"games": [{"Name": "Dune 2"}]}
                )
            }
        )
        self.assertEqual(status, 200, body)
        self.assertEqual(self.request("/data/thumbnails/doom.png")[0], 404)
        library = json.loads(self.request("/data/games.json")[1])["games"]
        self.assertEqual([game["title"] for game in library], ["Dune 2"])

    def test_multipart_sync_accepts_export_and_thumbnail(self):
        body, content_type = self.multipart_body(
            {
                "games": [
                    {
                        "Name": "Goblins 3",
                        "Thumbnail": "thumbnails/goblins.jpg",
                    }
                ]
            },
            thumbnails=[("goblins.jpg", b"jpeg-bytes")],
        )
        status, response_body = self.request(
            "/api/sync",
            method="POST",
            data=body,
            headers={
                "Content-Type": content_type,
                "Authorization": f"Bearer {TOKEN}",
            },
        )
        self.assertEqual(status, 200, response_body)
        self.assertEqual(
            self.request("/data/thumbnails/goblins-3.jpg")[1], b"jpeg-bytes"
        )

    def test_invalid_sync_keeps_existing_library(self):
        status, _ = self.sync_json({"games": [{"Name": "Doom"}]})
        self.assertEqual(status, 200)
        original = self.request("/data/games.json")[1]

        status, body = self.sync_json({"games": [{"Description": "No title"}]})
        self.assertEqual(status, 400)
        self.assertIn("game has no title", json.loads(body)["error"])
        self.assertEqual(self.request("/data/games.json")[1], original)

        status, body = self.sync_json({"games": "invalid"})
        self.assertEqual(status, 400)
        self.assertEqual(self.request("/data/games.json")[1], original)

    def test_rejects_path_traversal_and_unexpected_archive_files(self):
        status, body = self.sync_zip(
            {
                "playnite-export.json": json.dumps({"games": []}),
                "../evil.txt": "nope",
            }
        )
        self.assertEqual(status, 400)
        self.assertIn("Unexpected file in archive", json.loads(body)["error"])

        status, body = self.sync_zip(
            {"playnite-export.json": b"{not-json"}
        )
        self.assertEqual(status, 400)

        status, _ = self.request(
            "/api/sync",
            method="POST",
            data=b"{}",
            headers={
                "Content-Type": "text/plain",
                "Authorization": f"Bearer {TOKEN}",
            },
        )
        self.assertEqual(status, 415)


if __name__ == "__main__":
    unittest.main()
