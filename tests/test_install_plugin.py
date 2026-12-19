import io
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import install_plugin  # noqa: E402


def make_zip(files):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return buffer.getvalue()


class FakeRunner:
    def __init__(self, files=None, returncode=0, stderr="", error=None):
        self.files = files or {}
        self.returncode = returncode
        self.stderr = stderr
        self.error = error
        self.commands = []

    def __call__(self, command, **kwargs):
        self.commands.append(command)
        if self.error is not None:
            raise self.error
        destination = Path(command[command.index("--dir") + 1])
        for name, content in self.files.items():
            (destination / name).write_bytes(content)
        return subprocess.CompletedProcess(
            command, self.returncode, "", self.stderr
        )


class InstallPluginTestCase(unittest.TestCase):
    def test_default_target_matches_requirement_and_script_is_executable(self):
        script = ROOT / "scripts" / "install_plugin.py"
        self.assertTrue(os.access(script, os.X_OK))
        self.assertEqual(
            str(install_plugin.DEFAULT_TARGET),
            "/mnt/c/Users/simon/AppData/Roaming/Playnite/Extensions/"
            "washabi-playnite-plugin",
        )

    def test_downloads_latest_release_plugin_with_gh_cli(self):
        runner = FakeRunner(
            files={"washabi-playnite-plugin-20261219.002832.0.0.zip": b"zip"}
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            archive = install_plugin.download_latest_plugin(
                Path(temp_dir), runner=runner
            )
            self.assertEqual(
                archive.name,
                "washabi-playnite-plugin-20261219.002832.0.0.zip",
            )
        self.assertEqual(
            runner.commands[0],
            [
                "gh",
                "release",
                "download",
                "--repo",
                "Zeemee7/washabi",
                "--pattern",
                "washabi-playnite-plugin-*.zip",
                "--dir",
                temp_dir,
            ],
        )

    def test_reports_gh_errors_and_missing_cli(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            with self.assertRaisesRegex(ValueError, "404"):
                install_plugin.download_latest_plugin(
                    Path(temp_dir),
                    runner=FakeRunner(returncode=1, stderr="HTTP 404: Not Found"),
                )
            with self.assertRaisesRegex(ValueError, "gh"):
                install_plugin.download_latest_plugin(
                    Path(temp_dir),
                    runner=FakeRunner(error=FileNotFoundError("gh")),
                )
            with self.assertRaisesRegex(ValueError, "exactly one"):
                install_plugin.download_latest_plugin(
                    Path(temp_dir), runner=FakeRunner()
                )

    def test_replaces_all_files_in_target_directory(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            archive_path = temp / "plugin.zip"
            archive_path.write_bytes(
                make_zip(
                    {
                        "extension.yaml": b"Id: washabi-exporter\n",
                        "logo.png": b"logo",
                        "Washabi.Playnite.dll": b"dll",
                    }
                )
            )
            target = temp / "Extensions" / "washabi-playnite-plugin"
            target.mkdir(parents=True)
            (target / "stale.txt").write_text("old\n", encoding="utf-8")
            (target / "extension.yaml").write_text("old\n", encoding="utf-8")

            install_plugin.install_archive(archive_path, target)

            self.assertEqual(
                sorted(path.name for path in target.iterdir()),
                ["Washabi.Playnite.dll", "extension.yaml", "logo.png"],
            )
            self.assertEqual(
                (target / "Washabi.Playnite.dll").read_bytes(), b"dll"
            )
            self.assertEqual(
                [path.name for path in target.parent.iterdir()],
                ["washabi-playnite-plugin"],
            )

    def test_rejects_unsafe_archive_paths_without_touching_target(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            archive_path = temp / "plugin.zip"
            target = temp / "plugin"
            target.mkdir()
            (target / "keep.txt").write_text("keep\n", encoding="utf-8")

            for unsafe_name in ("../escape.txt", "/absolute.txt", "a\\b.txt"):
                with self.subTest(name=unsafe_name):
                    archive_path.write_bytes(make_zip({unsafe_name: b"bad"}))
                    with self.assertRaises(ValueError):
                        install_plugin.install_archive(archive_path, target)
                    self.assertEqual(
                        (target / "keep.txt").read_text(encoding="utf-8"),
                        "keep\n",
                    )
                    self.assertEqual(
                        sorted(path.name for path in temp.iterdir()),
                        ["plugin", "plugin.zip"],
                    )

    def test_downloads_latest_release_and_installs_plugin(self):
        archive = make_zip(
            {
                "extension.yaml": b"Id: washabi-exporter\n",
                "logo.png": b"logo",
                "Washabi.Playnite.dll": b"dll",
            }
        )
        archive_name = "washabi-playnite-plugin-20261219.002832.0.0.zip"

        def fake_downloader(destination):
            archive_path = destination / archive_name
            archive_path.write_bytes(archive)
            return archive_path

        with tempfile.TemporaryDirectory() as temp_dir:
            target = Path(temp_dir) / "Extensions" / "washabi-playnite-plugin"

            installed = install_plugin.install_latest(
                target, downloader=fake_downloader
            )

            self.assertEqual(installed, archive_name)
            self.assertEqual(
                sorted(path.name for path in target.iterdir()),
                ["Washabi.Playnite.dll", "extension.yaml", "logo.png"],
            )

    def test_reports_locked_target_and_keeps_existing_installation(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            archive_path = temp / "plugin.zip"
            archive_path.write_bytes(make_zip({"extension.yaml": b"new"}))
            target = temp / "plugin"
            target.mkdir()
            (target / "keep.txt").write_text("keep\n", encoding="utf-8")

            with mock.patch.object(
                Path, "rename", side_effect=PermissionError("locked")
            ):
                with self.assertRaisesRegex(ValueError, "Close Playnite"):
                    install_plugin.install_archive(archive_path, target)

            self.assertEqual(
                (target / "keep.txt").read_text(encoding="utf-8"), "keep\n"
            )
            self.assertEqual(
                sorted(path.name for path in temp.iterdir()),
                ["plugin", "plugin.zip"],
            )

    def test_install_archive_failure_keeps_existing_target(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            archive_path = temp / "broken.zip"
            archive_path.write_bytes(b"not a zip")
            target = temp / "plugin"
            target.mkdir()
            (target / "keep.txt").write_text("keep\n", encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "Invalid plugin archive"):
                install_plugin.install_archive(archive_path, target)

            self.assertEqual(
                (target / "keep.txt").read_text(encoding="utf-8"), "keep\n"
            )
            self.assertEqual(
                sorted(path.name for path in temp.iterdir()),
                ["broken.zip", "plugin"],
            )


if __name__ == "__main__":
    unittest.main()
