#!/usr/bin/env python3
"""Validate release versions and stamp the Playnite plugin version."""

import re
import sys
from datetime import datetime
from pathlib import Path

RELEASE_VERSION_PATTERN = re.compile(
    r"^(?P<date>[1-9][0-9]{7})\.(?P<time>[0-9]{6})\.0\.0$"
)
VERSION_LINE = re.compile(r"^Version\s*:.*$", re.MULTILINE)


def parse_release_version(version):
    match = RELEASE_VERSION_PATTERN.fullmatch(version)
    if not match:
        raise ValueError(f"Not a release version: {version}")
    datetime.strptime(
        match.group("date") + match.group("time"), "%Y%m%d%H%M%S"
    )
    return match


def playnite_version(version):
    """Return the release version, which is a valid .NET version itself."""
    parse_release_version(version)
    return version


def stamp_manifest(path, version):
    stamped_version = playnite_version(version)
    manifest_path = Path(path)
    text = manifest_path.read_text(encoding="utf-8")
    updated, count = VERSION_LINE.subn(
        f"Version: {stamped_version}", text, count=1
    )
    if count != 1:
        raise ValueError(f"No Version field found in {manifest_path}")
    manifest_path.write_text(updated, encoding="utf-8")
    return stamped_version


def main(argv):
    if len(argv) < 2:
        print(
            "Usage: plugin_release.py validate <version> | playnite-version "
            "<version> | stamp-manifest <path> <version>",
            file=sys.stderr,
        )
        return 2

    command = argv[1]
    try:
        if command == "validate" and len(argv) == 3:
            parse_release_version(argv[2])
        elif command == "playnite-version" and len(argv) == 3:
            print(playnite_version(argv[2]))
        elif command == "stamp-manifest" and len(argv) == 4:
            print(stamp_manifest(argv[2], argv[3]))
        else:
            print(f"Invalid arguments: {' '.join(argv[1:])}", file=sys.stderr)
            return 2
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
