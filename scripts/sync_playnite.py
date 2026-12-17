#!/usr/bin/env python3
"""Synchronize the washabi game library with a Playnite JSON export."""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import shutil
import sys
import tempfile
import unicodedata
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = ROOT / "data" / "games.json"
PLACEHOLDER_THUMBNAIL = "../assets/thumbnail-placeholder.svg"

_TAG_RE = re.compile(r"<[^>]+>")
_WHITESPACE_RE = re.compile(r"\s+")
_YEAR_RE = re.compile(r"\b(\d{4})\b")
_SLUG_RE = re.compile(r"[^a-z0-9]+")

_THUMBNAIL_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".avif", ".svg"}
_REMOTE_THUMBNAIL_PREFIXES = ("http://", "https://", "data:image/")


def _first_value(game: dict[str, Any], *keys: str) -> Any:
    """Return the first non-null value matching any of the keys (case-insensitive)."""
    for key in keys:
        if key in game and game[key] is not None:
            return game[key]

    lowered = {str(key).lower(): value for key, value in game.items()}
    for key in keys:
        value = lowered.get(key.lower())
        if value is not None:
            return value
    return None


def plain_text(value: Any) -> str:
    """Convert a value, possibly containing HTML, to single-line plain text."""
    if value is None:
        return ""
    text = _TAG_RE.sub(" ", str(value))
    text = html.unescape(text)
    return _WHITESPACE_RE.sub(" ", text).strip()


def resolve_thumbnail(value: Any, base_dir: Path) -> str | Path | None:
    """Resolve a thumbnail to either a URL string or a local image file path."""
    if value is None:
        return None

    text = str(value).strip()
    if not text:
        return None

    if text.lower().startswith(_REMOTE_THUMBNAIL_PREFIXES):
        return text

    path = Path(text)
    if not path.is_absolute():
        path = base_dir / path
    try:
        path = path.resolve(strict=True)
    except OSError:
        return None

    if not path.is_file() or path.suffix.lower() not in _THUMBNAIL_SUFFIXES:
        return None
    return path


def extract_genres(value: Any) -> list[str]:
    if value is None:
        return []

    if isinstance(value, str):
        items: list[Any] = re.split(r"[,;]", value)
    elif isinstance(value, (list, tuple)):
        items = list(value)
    else:
        items = [value]

    genres: list[str] = []
    seen: set[str] = set()
    for item in items:
        if isinstance(item, dict):
            item = _first_value(item, "Name", "name", "title")
        name = plain_text(item)
        key = name.casefold()
        if name and key not in seen:
            seen.add(key)
            genres.append(name)
    return genres


def _parse_year(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        year = int(value)
    elif isinstance(value, str):
        match = _YEAR_RE.search(value)
        if not match:
            return None
        year = int(match.group(1))
    else:
        return None
    return year if 1000 <= year <= 2999 else None


def extract_year(game: dict[str, Any]) -> int | None:
    for key in ("ReleaseDate", "releaseDate", "release_date"):
        value = _first_value(game, key)
        if value is None:
            continue
        if isinstance(value, dict):
            year = _parse_year(_first_value(value, "Year", "year"))
        else:
            year = _parse_year(value)
        if year is not None:
            return year

    fallback = _first_value(
        game, "ReleaseYear", "releaseYear", "release_year", "Year", "year"
    )
    return _parse_year(fallback)


def slugify(title: str) -> str:
    normalized = (
        unicodedata.normalize("NFKD", title)
        .encode("ascii", "ignore")
        .decode("ascii")
        .lower()
    )
    slug = _SLUG_RE.sub("-", normalized).strip("-")
    return slug or "game"


def extract_raw_games(data: Any) -> list[dict[str, Any]]:
    if isinstance(data, list):
        raw_games = data
    elif isinstance(data, dict):
        raw_games = next(
            (value for key, value in data.items() if str(key).lower() == "games"),
            None,
        )
        if raw_games is None:
            raise ValueError('Playnite export must contain a "games" array')
    else:
        raise ValueError("Playnite export must be a JSON object or array")

    if not isinstance(raw_games, list):
        raise ValueError('"games" must be an array')

    for index, raw in enumerate(raw_games):
        if not isinstance(raw, dict):
            raise ValueError(f"Game at index {index} is not an object")
    return raw_games


def normalize_game(
    raw: dict[str, Any], base_dir: Path | None = None
) -> dict[str, Any]:
    title = plain_text(_first_value(raw, "Name", "name", "Title", "title"))
    if not title:
        raise ValueError("game has no title")

    description = plain_text(_first_value(raw, "Description", "description"))
    genres = extract_genres(
        _first_value(raw, "Genres", "genres", "Genre", "genre")
    )
    year = extract_year(raw)
    thumbnail = resolve_thumbnail(
        _first_value(
            raw,
            "Thumbnail",
            "thumbnail",
            "ThumbnailPath",
            "thumbnail_path",
            "CoverImage",
            "coverImage",
            "cover_image",
        ),
        base_dir or Path.cwd(),
    )

    return {
        "title": title,
        "genre": ", ".join(genres),
        "year": year,
        "description": description,
        "thumbnail": thumbnail,
    }


def build_library(
    raw_games: list[dict[str, Any]],
    base_dir: Path | None = None,
    thumbnail_copies: list[tuple[Path, str]] | None = None,
) -> dict[str, Any]:
    games = []
    for index, raw in enumerate(raw_games):
        try:
            games.append(normalize_game(raw, base_dir))
        except ValueError as error:
            raise ValueError(f"Game at index {index}: {error}") from error

    games.sort(key=lambda game: (game["title"].casefold(), game["title"]))

    slug_counts: dict[str, int] = {}
    library_games = []
    for game in games:
        base_slug = slugify(game["title"])
        count = slug_counts.get(base_slug, 0) + 1
        slug_counts[base_slug] = count
        game_id = base_slug if count == 1 else f"{base_slug}-{count}"

        thumbnail = game["thumbnail"]
        if isinstance(thumbnail, Path):
            suffix = (
                ".jpg"
                if thumbnail.suffix.lower() == ".jpeg"
                else thumbnail.suffix.lower()
            )
            filename = f"{game_id}{suffix}"
            thumbnail_url = f"thumbnails/{filename}"
            if thumbnail_copies is not None:
                thumbnail_copies.append((thumbnail, filename))
        else:
            thumbnail_url = thumbnail or PLACEHOLDER_THUMBNAIL

        library_games.append(
            {
                "id": game_id,
                "title": game["title"],
                "genre": game["genre"],
                "year": game["year"],
                "description": game["description"],
                "thumbnail": thumbnail_url,
            }
        )

    return {"games": library_games}


def load_existing_games(output_path: Path) -> dict[str, dict[str, Any]]:
    try:
        data = json.loads(output_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}

    games = data.get("games") if isinstance(data, dict) else None
    if not isinstance(games, list):
        return {}
    return {
        game["id"]: game
        for game in games
        if isinstance(game, dict) and isinstance(game.get("id"), str)
    }


def write_library(
    library: dict[str, Any],
    output_path: Path,
    thumbnail_copies: list[tuple[Path, str]] | None = None,
) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(library, indent=2, ensure_ascii=False) + "\n"

    thumbnails_dir = output_path.parent / "thumbnails"
    staging_dir: Path | None = Path(
        tempfile.mkdtemp(dir=output_path.parent, prefix=".thumbnails-")
    )
    temp_name: str | None = None
    backup_dir: Path | None = None

    try:
        for source, filename in thumbnail_copies or []:
            shutil.copyfile(source, staging_dir / filename)

        descriptor, temp_name = tempfile.mkstemp(
            dir=output_path.parent, prefix=".games-", suffix=".tmp", text=True
        )
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())

        if thumbnails_dir.exists():
            backup_dir = Path(
                tempfile.mkdtemp(dir=output_path.parent, prefix=".thumbnails-old-")
            )
            os.rmdir(backup_dir)
            os.replace(thumbnails_dir, backup_dir)

        try:
            os.replace(staging_dir, thumbnails_dir)
            staging_dir = None
            os.replace(temp_name, output_path)
            temp_name = None
        except BaseException:
            if thumbnails_dir.exists():
                shutil.rmtree(thumbnails_dir, ignore_errors=True)
            if backup_dir is not None and backup_dir.exists():
                os.replace(backup_dir, thumbnails_dir)
                backup_dir = None
            raise
    finally:
        if temp_name is not None:
            try:
                os.unlink(temp_name)
            except OSError:
                pass
        if staging_dir is not None and staging_dir.exists():
            shutil.rmtree(staging_dir, ignore_errors=True)
        if backup_dir is not None and backup_dir.exists():
            shutil.rmtree(backup_dir, ignore_errors=True)


def sync(
    source_path: str | Path, output_path: str | Path = DEFAULT_OUTPUT
) -> dict[str, Any]:
    """Replace the washabi library with the games found in a Playnite export."""
    source_path = Path(source_path)
    output_path = Path(output_path)

    data = json.loads(source_path.read_text(encoding="utf-8"))
    thumbnail_copies: list[tuple[Path, str]] = []
    library = build_library(
        extract_raw_games(data), source_path.parent, thumbnail_copies
    )

    previous = load_existing_games(output_path)
    current = {game["id"]: game for game in library["games"]}

    added = [game["title"] for game_id, game in current.items() if game_id not in previous]
    removed = [
        str(game.get("title", game_id))
        for game_id, game in previous.items()
        if game_id not in current
    ]
    updated = [
        game["title"]
        for game_id, game in current.items()
        if game_id in previous and previous[game_id] != game
    ]

    write_library(library, output_path, thumbnail_copies)

    return {
        "added": added,
        "updated": updated,
        "removed": removed,
        "total": len(current),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Synchronize the washabi game library with a Playnite JSON export. "
            "Games present in Playnite are added or updated; games missing from "
            "Playnite are removed."
        )
    )
    parser.add_argument("source", type=Path, help="path to the Playnite JSON export")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help=f"washabi library file to write (default: {DEFAULT_OUTPUT})",
    )
    args = parser.parse_args(argv)

    try:
        result = sync(args.source, args.output)
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    changes = [
        ("Added", result["added"]),
        ("Updated", result["updated"]),
        ("Removed", result["removed"]),
    ]
    if any(items for _, items in changes):
        for label, titles in changes:
            for title in titles:
                print(f"{label}: {title}")
    else:
        print("Library is already up to date.")

    print(f"Synchronized {result['total']} games into {args.output}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
