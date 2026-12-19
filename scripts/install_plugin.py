#!/usr/bin/env python3
"""Install the latest Washabi Sync Playnite extension from GitHub releases."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

REPOSITORY = "Zeemee7/washabi"
PLUGIN_ASSET_PATTERN = "washabi-playnite-plugin-*.zip"
DEFAULT_TARGET = Path(
    "/mnt/c/Users/simon/AppData/Roaming/Playnite/Extensions/"
    "washabi-playnite-plugin"
)


def download_latest_plugin(
    destination: Path,
    runner=subprocess.run,
) -> Path:
    """Download the latest release's plugin zip with the GitHub CLI."""
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    command = [
        "gh",
        "release",
        "download",
        "--repo",
        REPOSITORY,
        "--pattern",
        PLUGIN_ASSET_PATTERN,
        "--dir",
        str(destination),
    ]
    try:
        result = runner(command, capture_output=True, text=True, check=False)
    except FileNotFoundError as error:
        raise ValueError(
            "GitHub CLI (gh) is required but was not found."
        ) from error
    if result.returncode != 0:
        message = (result.stderr or result.stdout or "").strip()
        raise ValueError(
            "Could not download the latest release"
            + (f": {message}" if message else ".")
        )

    archives = sorted(destination.glob(PLUGIN_ASSET_PATTERN))
    if len(archives) != 1:
        raise ValueError(
            "Latest release must contain exactly one "
            f"{PLUGIN_ASSET_PATTERN} asset."
        )
    return archives[0]


def extract_archive(archive_path: Path, destination: Path) -> None:
    """Safely extract a plugin zip archive into a staging directory."""
    try:
        archive = zipfile.ZipFile(archive_path)
    except zipfile.BadZipFile as error:
        raise ValueError("Invalid plugin archive.") from error

    destination_resolved = destination.resolve()
    seen: set[PurePosixPath] = set()
    with archive:
        for info in archive.infolist():
            if info.is_dir():
                continue
            name = info.filename
            if "\\" in name:
                raise ValueError(f"Invalid path in archive: {name}")
            path = PurePosixPath(name)
            if (
                path.is_absolute()
                or not path.parts
                or any(
                    part in ("", ".", "..") or ":" in part
                    for part in path.parts
                )
            ):
                raise ValueError(f"Invalid path in archive: {name}")
            if path in seen:
                raise ValueError(f"Duplicate file in archive: {name}")
            seen.add(path)

            target = destination.joinpath(*path.parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            target_resolved = target.resolve()
            try:
                target_resolved.relative_to(destination_resolved)
            except ValueError as error:
                raise ValueError(f"Invalid path in archive: {name}") from error

            with archive.open(info) as source, target.open("wb") as output:
                shutil.copyfileobj(source, output)

    if not seen:
        raise ValueError("Plugin archive is empty.")


def install_archive(archive_path: Path, target: Path) -> Path:
    """Replace the target extension directory with an extracted archive."""
    target = Path(target)
    if target.is_symlink():
        raise ValueError(f"Target must not be a symbolic link: {target}")
    if target.exists() and not target.is_dir():
        raise ValueError(f"Target is not a directory: {target}")

    parent = target.parent
    parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=".washabi-plugin-", dir=parent))
    staging.chmod(0o755)
    try:
        extract_archive(archive_path, staging)
        if target.exists():
            backup = Path(
                tempfile.mkdtemp(prefix=".washabi-plugin-backup-", dir=parent)
            )
            backup.rmdir()
            try:
                target.rename(backup)
            except PermissionError as error:
                raise ValueError(
                    "Could not replace the extension while its files are in "
                    f"use. Close Playnite and run the script again: {target}"
                ) from error
            try:
                staging.rename(target)
            except OSError:
                backup.rename(target)
                raise
            shutil.rmtree(backup)
        else:
            staging.rename(target)
    finally:
        if staging.exists():
            shutil.rmtree(staging)
    return target


def install_latest(
    target: Path = DEFAULT_TARGET,
    downloader=download_latest_plugin,
) -> str:
    with tempfile.TemporaryDirectory(prefix="washabi-plugin-") as temp_dir:
        archive_path = downloader(Path(temp_dir))
        install_archive(archive_path, target)
    return archive_path.name


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Fetch the latest Washabi Sync extension release and install it "
            "into the local Playnite extensions directory."
        )
    )
    parser.add_argument(
        "--target",
        type=Path,
        default=DEFAULT_TARGET,
        help=f"Playnite extension directory to replace (default: {DEFAULT_TARGET})",
    )
    args = parser.parse_args(argv)

    try:
        archive_name = install_latest(args.target)
    except (ValueError, OSError) as error:
        print(f"Could not install the Playnite extension: {error}", file=sys.stderr)
        return 1

    print(f"Installed {archive_name} to {args.target}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
