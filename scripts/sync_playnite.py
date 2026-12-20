#!/usr/bin/env python3
"""Synchronize the Washabi game library with a Playnite JSON export."""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import shutil
import sys
import tempfile
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = ROOT / "data" / "games.json"
PLACEHOLDER_THUMBNAIL = "../assets/thumbnail-placeholder.svg"

_TAG_RE = re.compile(r"<[^>]+>")
_WHITESPACE_RE = re.compile(r"\s+")
_YEAR_RE = re.compile(r"\b(\d{4})\b")
_SLUG_RE = re.compile(r"[^a-z0-9]+")
_METADATA_HASH_RE = re.compile(r"^[0-9a-f]{64}$")
_ISO_FRACTION_RE = re.compile(r"^(.*\.\d{6})\d+([+-]\d{2}:?\d{2})$")

_THUMBNAIL_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".avif", ".svg"}
_REMOTE_THUMBNAIL_PREFIXES = ("http://", "https://", "data:image/")
_REQUIRED_METADATA_FIELDS = (
    "title",
    "description",
    "thumbnail",
    "year",
    "sourceLibraries",
    "criticScore",
    "added",
    "storeLinks",
    "completionStatus",
    "categories",
)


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


def _normalize_names(value: Any, *, split_strings: bool) -> list[str]:
    """Normalize a list of names: trim, dedupe case-insensitively, sort."""
    if value is None:
        return []

    if isinstance(value, str):
        items: list[Any] = re.split(r"[,;]", value) if split_strings else [value]
    elif isinstance(value, (list, tuple, set)):
        items = list(value)
    else:
        items = [value]

    names: list[str] = []
    seen: set[str] = set()
    for item in items:
        if isinstance(item, dict):
            item = _first_value(item, "Name", "name", "title")
        name = plain_text(item)
        key = name.casefold()
        if name and key not in seen:
            seen.add(key)
            names.append(name)
    return sorted(names, key=str.casefold)


def normalize_source_libraries(value: Any) -> list[str]:
    """Normalize a list of source libraries: trim, dedupe, sort."""
    return _normalize_names(value, split_strings=True)


def normalize_categories(value: Any) -> list[str]:
    """Normalize a list of categories: trim, dedupe, sort."""
    return _normalize_names(value, split_strings=False)


def normalize_store_links(value: Any) -> list[dict[str, str]]:
    """Normalize store links into sorted, deduplicated name/url objects."""
    if value is None:
        return []

    if isinstance(value, (dict, str)):
        items: list[Any] = [value]
    elif isinstance(value, (list, tuple, set)):
        items = list(value)
    else:
        items = [value]

    links: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for item in items:
        if isinstance(item, dict):
            name = plain_text(_first_value(item, "Name", "name", "title"))
            url = plain_text(_first_value(item, "Url", "url", "URL", "href", "Href"))
        elif isinstance(item, str):
            name = ""
            url = plain_text(item)
        else:
            continue
        if not url:
            continue
        key = (name.casefold(), url.casefold())
        if key in seen:
            continue
        seen.add(key)
        links.append({"name": name, "url": url})

    links.sort(
        key=lambda link: (
            link["name"].casefold(),
            link["url"].casefold(),
            link["name"],
            link["url"],
        )
    )
    return links


def extract_source_libraries(raw: dict[str, Any]) -> list[str]:
    return normalize_source_libraries(
        _first_value(
            raw,
            "SourceLibraries",
            "sourceLibraries",
            "source_libraries",
            "SourceLibrary",
            "sourceLibrary",
            "Sources",
            "sources",
            "Libraries",
            "libraries",
            "Source",
            "source",
        )
    )


def extract_categories(raw: dict[str, Any]) -> list[str]:
    return normalize_categories(
        _first_value(raw, "Categories", "categories", "Category", "category")
    )


def extract_store_links(raw: dict[str, Any]) -> list[dict[str, str]]:
    return normalize_store_links(
        _first_value(
            raw,
            "StoreLinks",
            "storeLinks",
            "store_links",
            "Links",
            "links",
        )
    )


def extract_critic_score(raw: dict[str, Any]) -> int | None:
    value = _first_value(raw, "CriticScore", "criticScore", "critic_score")
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        score = int(value)
    elif isinstance(value, str):
        match = re.search(r"-?\d+", value)
        if not match:
            return None
        score = int(match.group())
    else:
        return None
    return score if 0 <= score <= 100 else None


def parse_added(value: Any) -> str | None:
    """Normalize a Playnite date-added value to canonical UTC ISO time."""
    if isinstance(value, dict):
        value = _first_value(
            value, "Date", "date", "DateTime", "dateTime", "Value", "value"
        )
    if not isinstance(value, str):
        return None

    text = value.strip()
    if not text:
        return None
    if text.endswith("Z") or text.endswith("z"):
        text = text[:-1] + "+00:00"
    text = _ISO_FRACTION_RE.sub(r"\1\2", text)
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    parsed = parsed.astimezone(timezone.utc)
    if parsed.year < 1900:
        return None
    return parsed.strftime("%Y-%m-%dT%H:%M:%SZ")


def extract_added(raw: dict[str, Any]) -> str | None:
    return parse_added(
        _first_value(
            raw, "Added", "added", "DateAdded", "dateAdded", "date_added"
        )
    )


def extract_completion_status(raw: dict[str, Any]) -> str | None:
    value = _first_value(
        raw,
        "CompletionStatus",
        "completionStatus",
        "completion_status",
        "CompletionStatusName",
        "completionStatusName",
    )
    if isinstance(value, dict):
        value = _first_value(value, "Name", "name")
    status = plain_text(value)
    return status or None


def extract_hidden(raw: dict[str, Any]) -> bool:
    value = _first_value(raw, "Hidden", "hidden")
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in ("true", "1", "yes")
    return bool(value)


def _store_links_fingerprint(value: Any) -> str:
    return "\n".join(
        f"{link['name']}\t{link['url']}" for link in normalize_store_links(value)
    )


def metadata_hash(
    title: str,
    description: str,
    year: int | None,
    source_libraries: list[str],
    thumbnail_fingerprint: str,
    critic_score: int | None = None,
    added: str | None = None,
    store_links: Any = None,
    completion_status: str | None = None,
    categories: Any = None,
) -> str:
    """Compute a fast, versioned hash of the required game metadata."""
    digest = hashlib.sha256()
    digest.update(b"washabi-metadata-v2\n")
    fields = [
        title or "",
        description or "",
        "" if year is None else str(int(year)),
        "\n".join(normalize_source_libraries(source_libraries)),
        thumbnail_fingerprint or "missing",
        "" if critic_score is None else str(int(critic_score)),
        added or "",
        _store_links_fingerprint(store_links),
        completion_status or "",
        "\n".join(normalize_categories(categories)),
    ]
    for field in fields:
        data = field.encode("utf-8")
        digest.update(f"{len(data)}:".encode("ascii"))
        digest.update(data)
        digest.update(b"\n")
    return digest.hexdigest()


def _file_fingerprint(path: Path) -> str:
    try:
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        return "sha256:" + digest.hexdigest()
    except OSError:
        return "missing"


def _thumbnail_fingerprint(thumbnail: Any) -> str:
    if isinstance(thumbnail, Path):
        return _file_fingerprint(thumbnail)
    if isinstance(thumbnail, str):
        text = thumbnail.strip()
        if text.lower().startswith(_REMOTE_THUMBNAIL_PREFIXES):
            return "url:" + text
        if text and not text.endswith("thumbnail-placeholder.svg"):
            candidate = Path(text)
            if candidate.is_absolute() and candidate.is_file():
                return _file_fingerprint(candidate)
    return "missing"


def _stored_thumbnail_fingerprint(
    game: dict[str, Any], output_path: Path
) -> str:
    thumbnail = game.get("thumbnail")
    if not isinstance(thumbnail, str) or not thumbnail.strip():
        return "missing"
    text = thumbnail.strip()
    if text.lower().startswith(_REMOTE_THUMBNAIL_PREFIXES):
        return "url:" + text
    if text == PLACEHOLDER_THUMBNAIL or text.endswith("thumbnail-placeholder.svg"):
        return "missing"
    path = Path(text)
    if not path.is_absolute():
        path = output_path.parent / path
    if path.is_file():
        return _file_fingerprint(path)
    return "missing"


def missing_required_metadata(game: dict[str, Any]) -> bool:
    """Return whether a stored game structurally lacks required metadata."""
    if not isinstance(game.get("title"), str) or not game["title"].strip():
        return True
    for field in _REQUIRED_METADATA_FIELDS:
        if field not in game:
            return True
    if not isinstance(game.get("description"), str):
        return True
    if not isinstance(game.get("thumbnail"), str) or not game["thumbnail"].strip():
        return True
    year = game.get("year")
    if year is not None and (isinstance(year, bool) or not isinstance(year, int)):
        return True
    libraries = game.get("sourceLibraries")
    if not isinstance(libraries, list) or not all(
        isinstance(item, str) for item in libraries
    ):
        return True
    critic_score = game.get("criticScore")
    if critic_score is not None and (
        isinstance(critic_score, bool)
        or not isinstance(critic_score, int)
        or not 0 <= critic_score <= 100
    ):
        return True
    added = game.get("added")
    if added is not None and not isinstance(added, str):
        return True
    store_links = game.get("storeLinks")
    if not isinstance(store_links, list) or not all(
        isinstance(link, dict)
        and isinstance(link.get("name"), str)
        and isinstance(link.get("url"), str)
        for link in store_links
    ):
        return True
    completion_status = game.get("completionStatus")
    if completion_status is not None and not isinstance(completion_status, str):
        return True
    categories = game.get("categories")
    if not isinstance(categories, list) or not all(
        isinstance(item, str) for item in categories
    ):
        return True
    if not isinstance(game.get("metadataHash"), str) or not _METADATA_HASH_RE.match(
        game["metadataHash"]
    ):
        return True
    return False


def stored_metadata_hash(game: dict[str, Any], output_path: Path) -> str:
    stored = game.get("metadataHash")
    if isinstance(stored, str) and _METADATA_HASH_RE.match(stored):
        return stored
    year = game.get("year")
    if isinstance(year, bool) or not isinstance(year, int):
        year = None
    critic_score = game.get("criticScore")
    if (
        isinstance(critic_score, bool)
        or not isinstance(critic_score, int)
        or not 0 <= critic_score <= 100
    ):
        critic_score = None
    completion_status = game.get("completionStatus")
    if not isinstance(completion_status, str):
        completion_status = None
    added = game.get("added")
    if not isinstance(added, str):
        added = None
    return metadata_hash(
        plain_text(game.get("title")),
        plain_text(game.get("description")),
        year,
        normalize_source_libraries(game.get("sourceLibraries")),
        _stored_thumbnail_fingerprint(game, output_path),
        critic_score,
        added,
        game.get("storeLinks"),
        completion_status,
        game.get("categories"),
    )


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
    year = extract_year(raw)
    source_libraries = extract_source_libraries(raw)
    critic_score = extract_critic_score(raw)
    added = extract_added(raw)
    store_links = extract_store_links(raw)
    completion_status = extract_completion_status(raw)
    categories = extract_categories(raw)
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

    supplied_hash = _first_value(raw, "MetadataHash", "metadataHash", "metadata_hash")
    if isinstance(supplied_hash, str):
        supplied_hash = supplied_hash.strip().lower()
    if not isinstance(supplied_hash, str) or not _METADATA_HASH_RE.match(
        supplied_hash
    ):
        supplied_hash = metadata_hash(
            title,
            description,
            year,
            source_libraries,
            _thumbnail_fingerprint(thumbnail),
            critic_score,
            added,
            store_links,
            completion_status,
            categories,
        )

    return {
        "title": title,
        "year": year,
        "description": description,
        "sourceLibraries": source_libraries,
        "criticScore": critic_score,
        "added": added,
        "storeLinks": store_links,
        "completionStatus": completion_status,
        "categories": categories,
        "thumbnail": thumbnail,
        "playniteId": extract_playnite_id(raw),
        "metadataHash": supplied_hash,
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
    """Return the minimal identity and change detection data of the library."""
    return [
        {
            "id": game["id"],
            "title": str(game.get("title") or ""),
            "playniteId": game.get("playniteId"),
            "metadataHash": game.get("metadataHash")
            if isinstance(game.get("metadataHash"), str)
            else None,
            "missingMetadata": missing_required_metadata(game),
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
        if extract_hidden(raw):
            continue
        try:
            normalized.append(normalize_game(raw, source_path.parent))
        except ValueError as error:
            raise ValueError(f"Game at index {index}: {error}") from error
    return normalized


def _classify_games(
    existing_games: list[dict[str, Any]],
    normalized_games: list[dict[str, Any]],
) -> tuple[
    list[tuple[dict[str, Any], int | None]],
    list[str],
    list[int],
]:
    """Match incoming games one-to-one against existing games.

    Returns matched pairs (with the existing index or None for new games),
    skipped duplicate titles, and unmatched existing game indices.
    """
    unmatched = list(range(len(existing_games)))
    seen_ids: set[str] = set()
    results: list[tuple[dict[str, Any], int | None]] = []
    skipped: list[str] = []

    for game in normalized_games:
        playnite_id = _normalized_playnite_id(game.get("playniteId"))
        if playnite_id and playnite_id in seen_ids:
            skipped.append(game["title"])
            continue

        match_position = None
        for position, existing_index in enumerate(unmatched):
            if identity_matches(existing_games[existing_index], game):
                match_position = position
                break

        if playnite_id:
            seen_ids.add(playnite_id)

        if match_position is None:
            results.append((game, None))
        else:
            existing_index = unmatched.pop(match_position)
            results.append((game, existing_index))

    return results, skipped, unmatched


def _unique_id(base_slug: str, used_ids: set[str]) -> str:
    if base_slug not in used_ids:
        return base_slug
    suffix = 2
    while f"{base_slug}-{suffix}" in used_ids:
        suffix += 1
    return f"{base_slug}-{suffix}"


def _finalize_game(
    game: dict[str, Any],
    game_id: str,
    thumbnail_copies: list[tuple[Path, str]],
) -> dict[str, Any]:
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

    return {
        "id": game_id,
        "title": game["title"],
        "description": game["description"],
        "year": game["year"],
        "sourceLibraries": normalize_source_libraries(
            game.get("sourceLibraries")
        ),
        "criticScore": game.get("criticScore"),
        "added": game.get("added"),
        "storeLinks": normalize_store_links(game.get("storeLinks")),
        "completionStatus": game.get("completionStatus"),
        "categories": normalize_categories(game.get("categories")),
        "thumbnail": thumbnail_url,
        "playniteId": game.get("playniteId"),
        "metadataHash": game["metadataHash"],
    }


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
        finalized.append(_finalize_game(game, game_id, thumbnail_copies))
    return finalized


def _updated_game(
    game: dict[str, Any],
    existing: dict[str, Any],
    output_path: Path,
) -> bool:
    if missing_required_metadata(existing):
        return True
    if stored_metadata_hash(existing, output_path) != game["metadataHash"]:
        return True
    if (
        not str(existing.get("playniteId") or "").strip()
        and str(game.get("playniteId") or "").strip()
    ):
        return True
    return False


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


def _persist_games(
    existing_games: list[dict[str, Any]],
    changed_games: list[dict[str, Any]],
    thumbnail_copies: list[tuple[Path, str]],
    output_path: Path,
) -> None:
    thumbnails_dir = output_path.parent / "thumbnails"
    created_thumbnails: list[Path] = []
    try:
        for source, filename in thumbnail_copies:
            destination = thumbnails_dir / filename
            existed = destination.exists()
            _copy_file_atomic(source, destination)
            if not existed:
                created_thumbnails.append(destination)
        replacements = {game["id"]: game for game in changed_games}
        merged = [
            replacements.get(game["id"], game) for game in existing_games
        ]
        merged_ids = {game["id"] for game in merged}
        merged.extend(
            game for game in changed_games if game["id"] not in merged_ids
        )
        _atomic_write_library(_sort_games(merged), output_path)
        _prune_thumbnails(output_path, merged)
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
    """Add missing games and update changed games from a Playnite export."""
    source_path = Path(source_path)
    output_path = Path(output_path)
    existing_games = load_library(output_path)
    normalized = _load_normalized_export(source_path)

    classified, skipped, _ = _classify_games(existing_games, normalized)
    new_inputs: list[dict[str, Any]] = []
    updated_inputs: list[tuple[dict[str, Any], dict[str, Any]]] = []
    for game, existing_index in classified:
        if existing_index is None:
            new_inputs.append(game)
            continue
        existing = existing_games[existing_index]
        if _updated_game(game, existing, output_path):
            updated_inputs.append((game, existing))
        else:
            skipped.append(game["title"])

    thumbnail_copies: list[tuple[Path, str]] = []
    new_games = _finalize_new_games(
        new_inputs, existing_games, thumbnail_copies
    )
    updated_games = [
        _finalize_game(game, existing["id"], thumbnail_copies)
        for game, existing in updated_inputs
    ]
    changed_games = updated_games + new_games
    if changed_games:
        _persist_games(existing_games, changed_games, thumbnail_copies, output_path)

    return {
        "added": [game["title"] for game in new_games],
        "updated": [game["title"] for game in updated_games],
        "skipped": skipped,
        "total": len(existing_games) + len(new_games),
    }


def _validate_identities(raw_games: list[dict[str, Any]]) -> list[dict[str, Any]]:
    identities = []
    for index, raw in enumerate(raw_games):
        if extract_hidden(raw):
            continue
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
    classified, skipped, unmatched = _classify_games(
        existing_games, normalized
    )
    removed = [
        str(existing_games[index].get("title") or existing_games[index]["id"])
        for index in unmatched
    ]
    removed_set = set(unmatched)
    kept_games = [
        game
        for index, game in enumerate(existing_games)
        if index not in removed_set
    ]

    new_inputs: list[dict[str, Any]] = []
    updated_inputs: list[tuple[dict[str, Any], dict[str, Any]]] = []
    for game, existing_index in classified:
        if existing_index is None:
            new_inputs.append(game)
            continue
        existing = existing_games[existing_index]
        if _updated_game(game, existing, output_path):
            updated_inputs.append((game, existing))
        else:
            skipped.append(game["title"])

    thumbnail_copies: list[tuple[Path, str]] = []
    new_games = _finalize_new_games(new_inputs, kept_games, thumbnail_copies)
    updated_games = [
        _finalize_game(game, existing["id"], thumbnail_copies)
        for game, existing in updated_inputs
    ]
    replacements = {game["id"]: game for game in updated_games}
    final_games = _sort_games(
        [replacements.get(game["id"], game) for game in kept_games]
        + new_games
    )
    write_library({"games": final_games}, output_path, thumbnail_copies)

    return {
        "added": [game["title"] for game in new_games],
        "updated": [game["title"] for game in updated_games],
        "skipped": skipped,
        "removed": removed,
        "total": len(final_games),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Synchronize the Washabi game library with a Playnite JSON export. "
            "Missing games are added, changed or incomplete games are updated, "
            "and games missing or hidden in Playnite are removed."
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
