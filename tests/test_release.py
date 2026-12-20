import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import plugin_release  # noqa: E402

RELEASE_VERSION_RE = re.compile(r"^[1-9][0-9]{7}\.[0-9]{6}\.0\.0$")
SAMPLE_VERSION = "20261218.225400.0.0"


class PluginReleaseTestCase(unittest.TestCase):
    def test_validates_release_version(self):
        plugin_release.parse_release_version(SAMPLE_VERSION)
        for invalid in (
            "v1.2.3",
            "20261218225400.0.0-gabc1234-local",
            "20261218225400.0.0",
            "20261218.225400.0.0.0",
            "20261318.225400.0.0",
            "20261218.250000.0.0",
            "20261218.22540.0.0",
            "20261218.225400.0.1",
        ):
            with self.subTest(version=invalid), self.assertRaises(ValueError):
                plugin_release.parse_release_version(invalid)

    def test_maps_release_version_to_playnite_version(self):
        self.assertEqual(
            plugin_release.playnite_version(SAMPLE_VERSION),
            "20261218.225400.0.0",
        )

    def test_stamps_extension_manifest(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            manifest = Path(temp_dir) / "extension.yaml"
            manifest.write_text(
                "Id: washabi-exporter\nVersion: 3.0\nType: GenericPlugin\n",
                encoding="utf-8",
            )
            plugin_release.stamp_manifest(manifest, SAMPLE_VERSION)
            self.assertEqual(
                manifest.read_text(encoding="utf-8"),
                "Id: washabi-exporter\nVersion: 20261218.225400.0.0\n"
                "Type: GenericPlugin\n",
            )

    def test_release_script_pushes_main_and_version_tag(self):
        script = ROOT / "scripts" / "release.sh"
        self.assertTrue(os.access(script, os.X_OK))
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            remote = temp / "remote.git"
            work = temp / "work"
            self._git(temp, "init", "--bare", str(remote))
            self._git(temp, "init", "-b", "main", str(work))
            self._git(work, "config", "user.name", "Test")
            self._git(work, "config", "user.email", "test@example.com")
            (work / "file.txt").write_text("first\n", encoding="utf-8")
            self._git(work, "add", "file.txt")
            self._git(work, "commit", "-m", "chore: Initial commit")
            self._git(work, "remote", "add", "origin", str(remote))
            self._git(work, "push", "-u", "origin", "main")

            (work / "file.txt").write_text("second\n", encoding="utf-8")
            self._git(work, "commit", "-am", "feat: Second commit")
            local_commit = self._git(work, "rev-parse", "refs/heads/main")

            result = subprocess.run(
                [str(script)],
                cwd=work,
                capture_output=True,
                text=True,
                check=True,
            )
            version = result.stdout.strip()
            self.assertRegex(version, RELEASE_VERSION_RE)
            remote_commit = self._git(remote, "rev-parse", "refs/heads/main")
            tag_commit = self._git(
                remote, "rev-parse", f"refs/tags/{version}^{{commit}}"
            )
            self.assertEqual(remote_commit, local_commit)
            self.assertEqual(tag_commit, remote_commit)

    def _git(self, cwd, *args):
        return subprocess.run(
            ["git", *args],
            cwd=cwd,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()


if __name__ == "__main__":
    unittest.main()
