#!/usr/bin/env python3
"""Validate TrunkVer release tags and stamp the Playnite plugin version."""

import re
import sys
from datetime import datetime
from pathlib import Path

TRUNKVER_PATTERN = re.compile(
    r"^(?P<timestamp>[1-9][0-9]{13})\.0\.0-"
    r"g(?P<source>[0-9A-Za-z]+)-(?P<build>[0-9A-Za-z-]+)$"
)
VERSION_LINE = re.compile(r"^Version\s*:.*$", re.MULTILINE)


def parse_trunkver(tag):
    match = TRUNKVER_PATTERN.fullmatch(tag)
    if not match:
        raise ValueError(f"Not a TrunkVer release tag: {tag}")
    datetime.strptime(match.group("timestamp"), "%Y%m%d%H%M%S")
    return match


def playnite_version(tag):
    """Map a TrunkVer tag to a numeric .NET version accepted by Playnite.

    Playnite validates the extension manifest version with
    System.Version.TryParse, so it only accepts two to four numeric
    components. The UTC timestamp is therefore split into
    year.month.day.HHMMSS, which is deterministic, valid, and sortable.
    """
    timestamp = parse_trunkver(tag).group("timestamp")
    return (
        f"{timestamp[0:4]}.{timestamp[4:6]}.{timestamp[6:8]}.{timestamp[8:14]}"
    )


def stamp_manifest(path, tag):
    version = playnite_version(tag)
    manifest_path = Path(path)
    text = manifest_path.read_text(encoding="utf-8")
    updated, count = VERSION_LINE.subn(f"Version: {version}", text, count=1)
    if count != 1:
        raise ValueError(f"No Version field found in {manifest_path}")
    manifest_path.write_text(updated, encoding="utf-8")
    return version


def main(argv):
    if len(argv) < 2:
        print(
            "Usage: plugin_release.py validate <tag> | playnite-version <tag> | "
            "stamp-manifest <path> <tag>",
            file=sys.stderr,
        )
        return 2

    command = argv[1]
    try:
        if command == "validate" and len(argv) == 3:
            parse_trunkver(argv[2])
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
