#!/usr/bin/env python3
"""Synchronize the Washabi game library with a Playnite JSON export."""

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


def extract_playnite_id(raw: dict[str, Any]) -> str | None:
    """Extract the stable Playnite game GUID if the export provides one."""
    value = _first_value(
        raw, "PlayniteId", "playniteId", "playnite_id", "Id", "id"
    )
    if value is None or isinstance(value, (dict, list)):
        return None
    text = str(value).strip()
    return text or None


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
        "playniteId": extract_playnite_id(raw),
    }


def extract_identity(raw: dict[str, Any]) -> dict[str, Any]:
    """Extract the fields needed to identify a game during sync."""
    title = plain_text(_first_value(raw, "Name", "name", "Title", "title"))
    playnite_id = extract_playnite_id(raw)
    if not title and not playnite_id:
        raise ValueError("game has no title or id")
    return {"title": title, "playniteId": playnite_id}


def _normalized_playnite_id(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip().casefold()
    return text or None


def _title_key(game: dict[str, Any]) -> str:
    return _WHITESPACE_RE.sub(" ", str(game.get("title") or "")).strip().casefold()


def identity_matches(library_game: dict[str, Any], incoming: dict[str, Any]) -> bool:
    """Match a stored Washabi game with an incoming Playnite game.

    Playnite GUIDs are compared when both sides provide one. For legacy games
    or exports without a GUID, the title is used as a fallback so existing
    libraries keep matching without a migration.
    """
    library_id = _normalized_playnite_id(library_game.get("playniteId"))
    incoming_id = _normalized_playnite_id(incoming.get("playniteId"))
    if library_id and incoming_id:
        return library_id == incoming_id
    return _title_key(library_game) == _title_key(incoming)


def load_library(output_path: str | Path) -> list[dict[str, Any]]:
    output_path = Path(output_path)
    try:
        data = json.loads(output_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []

    games = data.get("games") if isinstance(data, dict) else None
    if not isinstance(games, list):
        return []
    return [
        game
        for game in games
        if isinstance(game, dict) and isinstance(game.get("id"), str)
    ]


def library_identities(output_path: str | Path) -> list[dict[str, Any]]:
    """Return the minimal identity information of the stored library."""
    return [
        {
            "id": game["id"],
            "title": str(game.get("title") or ""),
            "playniteId": game.get("playniteId"),
        }
        for game in load_library(output_path)
    ]


def _sort_games(games: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(
        games,
        key=lambda game: (
            str(game.get("title") or "").casefold(),
            str(game.get("title") or ""),
        ),
    )


def _load_normalized_export(
    source_path: Path,
) -> list[dict[str, Any]]:
    data = json.loads(source_path.read_text(encoding="utf-8"))
    raw_games = extract_raw_games(data)
    normalized = []
    for index, raw in enumerate(raw_games):
        try:
            normalized.append(normalize_game(raw, source_path.parent))
        except ValueError as error:
            raise ValueError(f"Game at index {index}: {error}") from error
    return normalized


def _select_new_games(
    existing_games: list[dict[str, Any]],
    normalized_games: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[str]]:
    """Split incoming games into missing games and already present ones."""
    unmatched_existing = list(existing_games)
    seen_ids: set[str] = set()
    new_games: list[dict[str, Any]] = []
    skipped: list[str] = []

    for game in normalized_games:
        playnite_id = _normalized_playnite_id(game.get("playniteId"))
        if playnite_id and playnite_id in seen_ids:
            skipped.append(game["title"])
            continue

        match_index = None
        for index, existing in enumerate(unmatched_existing):
            if identity_matches(existing, game):
                match_index = index
                break

        if playnite_id:
            seen_ids.add(playnite_id)

        if match_index is not None:
            unmatched_existing.pop(match_index)
            skipped.append(game["title"])
            continue
        new_games.append(game)

    return new_games, skipped


def _unique_id(base_slug: str, used_ids: set[str]) -> str:
    if base_slug not in used_ids:
        return base_slug
    suffix = 2
    while f"{base_slug}-{suffix}" in used_ids:
        suffix += 1
    return f"{base_slug}-{suffix}"


def _finalize_new_games(
    new_games: list[dict[str, Any]],
    existing_games: list[dict[str, Any]],
    thumbnail_copies: list[tuple[Path, str]],
) -> list[dict[str, Any]]:
    used_ids = {game["id"] for game in existing_games}
    finalized = []
    for game in _sort_games(new_games):
        game_id = _unique_id(slugify(game["title"]), used_ids)
        used_ids.add(game_id)

        thumbnail = game.get("thumbnail")
        if isinstance(thumbnail, Path):
            suffix = (
                ".jpg"
                if thumbnail.suffix.lower() == ".jpeg"
                else thumbnail.suffix.lower()
            )
            filename = f"{game_id}{suffix}"
            thumbnail_url = f"thumbnails/{filename}"
            thumbnail_copies.append((thumbnail, filename))
        else:
            thumbnail_url = thumbnail or PLACEHOLDER_THUMBNAIL

        finalized.append(
            {
                "id": game_id,
                "title": game["title"],
                "genre": game["genre"],
                "year": game["year"],
                "description": game["description"],
                "thumbnail": thumbnail_url,
                "playniteId": game.get("playniteId"),
            }
        )
    return finalized


def _atomic_write_library(
    games: list[dict[str, Any]], output_path: Path
) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps({"games": games}, indent=2, ensure_ascii=False) + "\n"
    descriptor, temp_name = tempfile.mkstemp(
        dir=output_path.parent, prefix=".games-", suffix=".tmp", text=True
    )
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, output_path)
        temp_name = None
    finally:
        if temp_name is not None:
            try:
                os.unlink(temp_name)
            except OSError:
                pass


def _copy_file_atomic(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temp_name = tempfile.mkstemp(
        dir=destination.parent, prefix=".thumb-"
    )
    os.close(descriptor)
    try:
        shutil.copyfile(source, temp_name)
        os.replace(temp_name, destination)
        temp_name = None
    finally:
        if temp_name is not None:
            try:
                os.unlink(temp_name)
            except OSError:
                pass


def _local_thumbnail_filename(game: dict[str, Any]) -> str | None:
    thumbnail = game.get("thumbnail")
    if not isinstance(thumbnail, str) or not thumbnail.startswith("thumbnails/"):
        return None
    name = thumbnail[len("thumbnails/") :]
    if not name or "/" in name or "\\" in name or name in (".", ".."):
        return None
    return name


def _prune_thumbnails(
    output_path: Path, games: list[dict[str, Any]]
) -> None:
    thumbnails_dir = output_path.parent / "thumbnails"
    if not thumbnails_dir.is_dir():
        return
    referenced = {
        name
        for game in games
        if (name := _local_thumbnail_filename(game)) is not None
    }
    for entry in thumbnails_dir.iterdir():
        if entry.is_file() and entry.name not in referenced:
            try:
                entry.unlink()
            except OSError:
                pass


def _persist_new_games(
    existing_games: list[dict[str, Any]],
    new_games: list[dict[str, Any]],
    thumbnail_copies: list[tuple[Path, str]],
    output_path: Path,
) -> None:
    thumbnails_dir = output_path.parent / "thumbnails"
    created_thumbnails: list[Path] = []
    try:
        for source, filename in thumbnail_copies:
            destination = thumbnails_dir / filename
            _copy_file_atomic(source, destination)
            created_thumbnails.append(destination)
        _atomic_write_library(_sort_games(existing_games + new_games), output_path)
    except BaseException:
        for destination in created_thumbnails:
            try:
                destination.unlink()
            except OSError:
                pass
        raise


def add_games(
    source_path: str | Path, output_path: str | Path = DEFAULT_OUTPUT
) -> dict[str, Any]:
    """Add games from a Playnite export that are missing from Washabi."""
    source_path = Path(source_path)
    output_path = Path(output_path)
    existing_games = load_library(output_path)
    normalized = _load_normalized_export(source_path)

    new_inputs, skipped = _select_new_games(existing_games, normalized)
    thumbnail_copies: list[tuple[Path, str]] = []
    new_games = _finalize_new_games(
        new_inputs, existing_games, thumbnail_copies
    )
    if new_games:
        _persist_new_games(
            existing_games, new_games, thumbnail_copies, output_path
        )

    return {
        "added": [game["title"] for game in new_games],
        "skipped": skipped,
        "total": len(existing_games) + len(new_games),
    }


def _validate_identities(raw_games: list[dict[str, Any]]) -> list[dict[str, Any]]:
    identities = []
    for index, raw in enumerate(raw_games):
        try:
            identities.append(extract_identity(raw))
        except ValueError as error:
            raise ValueError(f"Game at index {index}: {error}") from error
    return identities


def _reconcile_existing(
    existing_games: list[dict[str, Any]],
    identities: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[str]]:
    unmatched_incoming = list(identities)
    kept: list[dict[str, Any]] = []
    removed: list[str] = []
    for game in existing_games:
        match_index = None
        for index, identity in enumerate(unmatched_incoming):
            if identity_matches(game, identity):
                match_index = index
                break
        if match_index is None:
            removed.append(str(game.get("title") or game.get("id")))
        else:
            unmatched_incoming.pop(match_index)
            kept.append(game)
    return kept, removed


def reconcile_library(
    source_path: str | Path, output_path: str | Path = DEFAULT_OUTPUT
) -> dict[str, Any]:
    """Remove Washabi games that are no longer present in the Playnite export."""
    source_path = Path(source_path)
    output_path = Path(output_path)
    data = json.loads(source_path.read_text(encoding="utf-8"))
    identities = _validate_identities(extract_raw_games(data))

    existing_games = load_library(output_path)
    kept, removed = _reconcile_existing(existing_games, identities)
    if removed:
        _atomic_write_library(kept, output_path)
    _prune_thumbnails(output_path, kept)

    return {"removed": removed, "total": len(kept)}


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
        for game in library["games"]:
            filename = _local_thumbnail_filename(game)
            if filename is None:
                continue
            source = thumbnails_dir / filename
            if source.is_file():
                shutil.copyfile(source, staging_dir / filename)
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
    """Incrementally synchronize a Washabi library with a Playnite export."""
    source_path = Path(source_path)
    output_path = Path(output_path)

    existing_games = load_library(output_path)
    normalized = _load_normalized_export(source_path)
    identities = [
        {"title": game["title"], "playniteId": game["playniteId"]}
        for game in normalized
    ]

    new_inputs, skipped = _select_new_games(existing_games, normalized)
    kept_games, removed = _reconcile_existing(existing_games, identities)
    thumbnail_copies: list[tuple[Path, str]] = []
    new_games = _finalize_new_games(
        new_inputs, kept_games, thumbnail_copies
    )
    final_games = _sort_games(kept_games + new_games)
    write_library({"games": final_games}, output_path, thumbnail_copies)

    return {
        "added": [game["title"] for game in new_games],
        "skipped": skipped,
        "removed": removed,
        "total": len(final_games),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Synchronize the Washabi game library with a Playnite JSON export. "
            "Games missing from Washabi are added; games missing from Playnite "
            "are removed. Existing games are left untouched."
        )
    )
    parser.add_argument("source", type=Path, help="path to the Playnite JSON export")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help=f"Washabi library file to write (default: {DEFAULT_OUTPUT})",
    )
    args = parser.parse_args(argv)

    try:
        result = sync(args.source, args.output)
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    changes = [
        ("Added", result["added"]),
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
