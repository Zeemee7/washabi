#!/usr/bin/env python3
"""Serve the Washabi web app and accept Playnite library syncs over HTTP."""

from __future__ import annotations

import argparse
import email.policy
import hmac
import json
import mimetypes
import os
import posixpath
import shutil
import sys
import tempfile
import threading
import zipfile
from email.parser import BytesParser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

import sync_playnite

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8000
DEFAULT_MAX_UPLOAD_BYTES = 2 * 1024 * 1024 * 1024
DEFAULT_VERSION = "dev"
SYNC_API_VERSION = 1
SYNC_API_VERSION_HEADER = "X-Washabi-Sync-Api-Version"
SYNC_LIBRARY_PATH = "/api/sync/library"
SYNC_GAMES_PATH = "/api/sync/games"
SYNC_RECONCILE_PATH = "/api/sync/reconcile"
HEALTH_PATH = "/api/health"
VERSION_PATH = "/api/version"

STATIC_FILES = {"/index.html", "/styles.css", "/app.js"}


class WashabiServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(
        self,
        server_address: tuple[str, int],
        site_root: Path,
        data_dir: Path,
        sync_token: str | None,
        max_upload_bytes: int = DEFAULT_MAX_UPLOAD_BYTES,
        version: str = DEFAULT_VERSION,
    ) -> None:
        self.site_root = Path(site_root).resolve()
        self.data_dir = Path(data_dir).resolve()
        self.sync_token = sync_token or None
        self.max_upload_bytes = max_upload_bytes
        self.version = version.strip() or DEFAULT_VERSION
        self.sync_lock = threading.Lock()
        super().__init__(server_address, WashabiHandler)


class WashabiHandler(BaseHTTPRequestHandler):
    server_version = "Washabi"
    protocol_version = "HTTP/1.1"

    @property
    def washabi_server(self) -> WashabiServer:
        return self.server  # type: ignore[return-value]

    def do_GET(self) -> None:
        self._serve_http(send_body=True)

    def do_HEAD(self) -> None:
        self._serve_http(send_body=False)

    def do_POST(self) -> None:
        path = urlsplit(self.path).path
        if path not in (SYNC_GAMES_PATH, SYNC_RECONCILE_PATH):
            self.close_connection = True
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})
            return

        if not self._check_sync_access():
            return
        if not self._check_sync_api_version():
            return

        if path == SYNC_RECONCILE_PATH:
            self._handle_reconcile()
            return

        content_type = self.headers.get("Content-Type", "")
        media_type = content_type.split(";", 1)[0].strip().lower()
        if media_type not in (
            "application/json",
            "application/zip",
            "multipart/form-data",
        ):
            self.close_connection = True
            self._send_json(
                HTTPStatus.UNSUPPORTED_MEDIA_TYPE,
                {
                    "error": (
                        "Unsupported content type. Use application/json, "
                        "application/zip, or multipart/form-data."
                    )
                },
            )
            return

        length = self._validated_content_length()
        if length is None:
            return

        try:
            with tempfile.TemporaryDirectory(prefix="washabi-sync-") as temp_dir:
                source = self._prepare_source(
                    media_type, content_type, length, Path(temp_dir)
                )
                with self.washabi_server.sync_lock:
                    result = sync_playnite.add_games(
                        source, self.washabi_server.data_dir / "games.json"
                    )
        except ValueError as error:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(error)})
            return
        except OSError as error:
            self._send_json(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                {"error": f"Could not store the library: {error}"},
            )
            return

        self._send_json(HTTPStatus.OK, result)

    def _handle_reconcile(self) -> None:
        content_type = self.headers.get("Content-Type", "")
        media_type = content_type.split(";", 1)[0].strip().lower()
        if media_type != "application/json":
            self.close_connection = True
            self._send_json(
                HTTPStatus.UNSUPPORTED_MEDIA_TYPE,
                {"error": "Unsupported content type. Use application/json."},
            )
            return

        length = self._validated_content_length()
        if length is None:
            return

        try:
            with tempfile.TemporaryDirectory(prefix="washabi-sync-") as temp_dir:
                source = Path(temp_dir) / "playnite-export.json"
                source.write_bytes(self._read_body(length))
                with self.washabi_server.sync_lock:
                    result = sync_playnite.reconcile_library(
                        source, self.washabi_server.data_dir / "games.json"
                    )
        except ValueError as error:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(error)})
            return
        except OSError as error:
            self._send_json(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                {"error": f"Could not store the library: {error}"},
            )
            return

        self._send_json(HTTPStatus.OK, result)

    def _serve_http(self, send_body: bool) -> None:
        path = urlsplit(self.path).path
        if path == HEALTH_PATH:
            self._send_json(
                HTTPStatus.OK,
                {"status": "ok", "syncApiVersion": SYNC_API_VERSION},
                send_body=send_body,
            )
            return

        if path == VERSION_PATH:
            self._send_json(
                HTTPStatus.OK,
                {"version": self.washabi_server.version},
                send_body=send_body,
            )
            return

        if path == SYNC_LIBRARY_PATH:
            if not self._check_sync_access(send_body=send_body):
                return
            with self.washabi_server.sync_lock:
                games = sync_playnite.library_identities(
                    self.washabi_server.data_dir / "games.json"
                )
            self._send_json(
                HTTPStatus.OK,
                {"syncApiVersion": SYNC_API_VERSION, "games": games},
                send_body=send_body,
            )
            return

        target = self._resolve_static_path(path)
        if target is None or not target.is_file():
            self._send_json(
                HTTPStatus.NOT_FOUND, {"error": "Not found"}, send_body=send_body
            )
            return

        content_type = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        size = target.stat().st_size
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(size))
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if send_body:
            with target.open("rb") as handle:
                shutil.copyfileobj(handle, self.wfile)

    def _resolve_static_path(self, raw_path: str) -> Path | None:
        try:
            path = unquote(raw_path, errors="strict")
        except UnicodeDecodeError:
            return None
        if "\x00" in path or "\\" in path:
            return None

        normalized = posixpath.normpath(path)
        if not path.startswith("/"):
            return None
        if path.endswith("/") and normalized != "/":
            return None
        if any(part.startswith(".") for part in normalized.split("/") if part):
            return None
        if normalized == "/":
            normalized = "/index.html"

        server = self.washabi_server
        if normalized in STATIC_FILES or normalized.startswith("/assets/"):
            base = server.site_root
            relative = normalized.lstrip("/")
        elif normalized.startswith("/data/"):
            base = server.data_dir
            relative = normalized[len("/data/") :]
        else:
            return None

        if not relative or relative.endswith("/"):
            return None

        target = (base / relative).resolve()
        try:
            target.relative_to(base)
        except ValueError:
            return None
        return target

    def _check_sync_access(self, send_body: bool = True) -> bool:
        token = self.washabi_server.sync_token
        if not token:
            self.close_connection = True
            self._send_json(
                HTTPStatus.SERVICE_UNAVAILABLE,
                {"error": "Sync is not configured on this server."},
                send_body=send_body,
            )
            return False

        if not self._is_authorized(token):
            self.close_connection = True
            self._send_json(
                HTTPStatus.UNAUTHORIZED,
                {"error": "Unauthorized"},
                headers={"WWW-Authenticate": "Bearer"},
                send_body=send_body,
            )
            return False
        return True

    def _check_sync_api_version(self) -> bool:
        expected = str(SYNC_API_VERSION)
        provided = self.headers.get(SYNC_API_VERSION_HEADER, "").strip()
        if provided == expected:
            return True

        self.close_connection = True
        self._send_json(
            HTTPStatus.UPGRADE_REQUIRED,
            {
                "error": (
                    "Incompatible Washabi sync API version. This server "
                    f"requires sync API version {expected} in the "
                    f"{SYNC_API_VERSION_HEADER} header."
                ),
                "syncApiVersion": SYNC_API_VERSION,
            },
        )
        return False

    def _validated_content_length(self) -> int | None:
        length_header = self.headers.get("Content-Length")
        try:
            length = int(length_header) if length_header is not None else -1
        except ValueError:
            length = -1
        if length < 0:
            self.close_connection = True
            self._send_json(
                HTTPStatus.LENGTH_REQUIRED,
                {"error": "Content-Length header is required."},
            )
            return None
        if length > self.washabi_server.max_upload_bytes:
            self.close_connection = True
            self._send_json(
                HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                {"error": "Upload is too large."},
            )
            return None
        return length

    def _is_authorized(self, expected_token: str) -> bool:
        header = self.headers.get("Authorization", "")
        scheme, separator, credentials = header.partition(" ")
        if not separator or scheme.lower() != "bearer":
            return False
        provided = credentials.strip()
        return hmac.compare_digest(
            provided.encode("utf-8"), expected_token.encode("utf-8")
        )

    def _prepare_source(
        self, media_type: str, content_type: str, length: int, temp_dir: Path
    ) -> Path:
        export_path = temp_dir / "playnite-export.json"
        if media_type == "application/json":
            export_path.write_bytes(self._read_body(length))
            return export_path

        if media_type == "application/zip":
            archive_path = temp_dir / "upload.zip"
            self._read_body_to_file(archive_path, length)
            self._extract_archive(archive_path, temp_dir)
            return export_path

        self._prepare_multipart(
            self._read_body(length), content_type, temp_dir, export_path
        )
        return export_path

    def _read_body(self, length: int) -> bytes:
        chunks = []
        remaining = length
        while remaining > 0:
            chunk = self.rfile.read(min(64 * 1024, remaining))
            if not chunk:
                raise ValueError("Incomplete request body.")
            chunks.append(chunk)
            remaining -= len(chunk)
        return b"".join(chunks)

    def _read_body_to_file(self, target: Path, length: int) -> None:
        remaining = length
        with target.open("wb") as handle:
            while remaining > 0:
                chunk = self.rfile.read(min(64 * 1024, remaining))
                if not chunk:
                    raise ValueError("Incomplete request body.")
                handle.write(chunk)
                remaining -= len(chunk)

    def _prepare_multipart(
        self,
        body: bytes,
        content_type: str,
        temp_dir: Path,
        export_path: Path,
    ) -> None:
        message = BytesParser(policy=email.policy.default).parsebytes(
            b"Content-Type: "
            + content_type.encode("latin-1", errors="replace")
            + b"\r\nMIME-Version: 1.0\r\n\r\n"
            + body
        )
        if not message.is_multipart():
            raise ValueError("Invalid multipart request body.")

        export_payload: bytes | None = None
        thumbnails: list[tuple[str, bytes]] = []
        for part in message.iter_parts():
            if part.get_content_disposition() != "form-data":
                continue
            name = part.get_param("name", header="content-disposition")
            filename = part.get_filename()
            payload = part.get_payload(decode=True)
            if payload is None:
                continue

            if (
                name in ("export", "library", "playnite-export.json")
                or (filename and filename.lower() == "playnite-export.json")
            ):
                export_payload = payload
            elif filename:
                safe_name = _safe_thumbnail_name(filename)
                thumbnails.append((safe_name, payload))

        if export_payload is None:
            raise ValueError('Multipart request must contain an "export" JSON part.')

        export_path.write_bytes(export_payload)
        if thumbnails:
            thumbnail_dir = temp_dir / "thumbnails"
            thumbnail_dir.mkdir()
            for name, payload in thumbnails:
                (thumbnail_dir / name).write_bytes(payload)

    def _extract_archive(self, archive_path: Path, temp_dir: Path) -> None:
        limit = self.washabi_server.max_upload_bytes
        total_size = 0
        try:
            archive = zipfile.ZipFile(archive_path)
        except zipfile.BadZipFile as error:
            raise ValueError("Invalid zip archive.") from error

        with archive:
            info_by_name: dict[str, zipfile.ZipInfo] = {}
            for info in archive.infolist():
                if info.is_dir():
                    continue
                name = info.filename.replace("\\", "/")
                if name == "playnite-export.json":
                    canonical = name
                elif name.startswith("thumbnails/"):
                    rest = name[len("thumbnails/") :]
                    if "/" in rest:
                        raise ValueError(f"Invalid path in archive: {info.filename}")
                    _safe_thumbnail_name(rest)
                    canonical = "thumbnails/" + rest
                else:
                    raise ValueError(f"Unexpected file in archive: {info.filename}")

                if canonical in info_by_name:
                    raise ValueError(f"Duplicate file in archive: {info.filename}")
                total_size += info.file_size
                if total_size > limit:
                    raise ValueError("Extracted archive is too large.")
                info_by_name[canonical] = info

            if "playnite-export.json" not in info_by_name:
                raise ValueError("Archive must contain playnite-export.json.")

            for canonical, info in info_by_name.items():
                target = temp_dir / canonical
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(info) as source, target.open("wb") as destination:
                    shutil.copyfileobj(source, destination)

    def _send_json(
        self,
        status: HTTPStatus,
        payload: dict[str, object],
        headers: dict[str, str] | None = None,
        send_body: bool = True,
    ) -> None:
        body = (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(SYNC_API_VERSION_HEADER, str(SYNC_API_VERSION))
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        if send_body:
            self.wfile.write(body)


def _safe_thumbnail_name(filename: str) -> str:
    name = os.path.basename(filename.replace("\\", "/"))
    if not name or name in (".", ".."):
        raise ValueError(f"Invalid thumbnail filename: {filename}")
    if Path(name).suffix.lower() not in sync_playnite._THUMBNAIL_SUFFIXES:
        raise ValueError(f"Unsupported thumbnail type: {filename}")
    return name


def create_server(
    host: str = DEFAULT_HOST,
    port: int = DEFAULT_PORT,
    site_root: str | Path | None = None,
    data_dir: str | Path | None = None,
    sync_token: str | None = None,
    max_upload_bytes: int = DEFAULT_MAX_UPLOAD_BYTES,
    version: str | None = None,
) -> WashabiServer:
    root = Path(site_root) if site_root is not None else ROOT
    data = Path(data_dir) if data_dir is not None else root / "data"
    resolved_version = (
        version
        if version is not None
        else os.environ.get("WASHABI_VERSION", DEFAULT_VERSION)
    )
    return WashabiServer(
        (host, port),
        root,
        data,
        sync_token,
        max_upload_bytes=max_upload_bytes,
        version=resolved_version,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Serve the Washabi web app and HTTP sync endpoint."
    )
    parser.add_argument("--host", default=DEFAULT_HOST)
    parser.add_argument(
        "--port", type=int, default=int(os.environ.get("PORT", DEFAULT_PORT))
    )
    parser.add_argument("--site-root", type=Path, default=ROOT)
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path(os.environ.get("WASHABI_DATA_DIR", ROOT / "data")),
    )
    args = parser.parse_args(argv)

    token = os.environ.get("WASHABI_SYNC_TOKEN")
    server = create_server(
        args.host, args.port, args.site_root, args.data_dir, sync_token=token
    )
    state = "enabled" if token else "disabled (set WASHABI_SYNC_TOKEN)"
    print(
        f"Washabi server listening on http://{args.host}:{args.port} "
        f"(sync {state})",
        flush=True,
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
