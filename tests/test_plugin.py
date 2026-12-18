import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLUGIN_DIR = ROOT / "playnite"


def parse_manifest(text):
    fields = {}
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        key, value = line.split(":", 1)
        fields[key.strip()] = value.strip()
    return fields


class PlaynitePluginTestCase(unittest.TestCase):
    def test_manifest_declares_generic_plugin(self):
        manifest = parse_manifest(
            (PLUGIN_DIR / "extension.yaml").read_text(encoding="utf-8")
        )
        self.assertEqual(manifest["Type"], "GenericPlugin")
        self.assertTrue(manifest["Module"].endswith(".dll"))

    def test_powershell_script_extension_is_removed(self):
        self.assertEqual(list(PLUGIN_DIR.glob("*.psm1")), [])
        self.assertFalse((PLUGIN_DIR / "ExportWashabi.psm1").exists())

    def test_plugin_project_uses_playnite_sdk_and_library_event(self):
        project = (PLUGIN_DIR / "Washabi.Playnite.csproj").read_text(encoding="utf-8")
        source = (PLUGIN_DIR / "WashabiPlugin.cs").read_text(encoding="utf-8")
        self.assertIn("PlayniteSDK", project)
        self.assertIn("GenericPlugin", source)
        self.assertIn("OnLibraryUpdated", source)

    def test_config_example_has_expected_fields(self):
        config = json.loads(
            (PLUGIN_DIR / "config.example.json").read_text(encoding="utf-8")
        )
        self.assertIn("githubToken", config)
        self.assertEqual(config["repository"], "Zeemee7/washabi")
        self.assertEqual(config["branch"], "main")

    def test_workflow_publishes_plugin_artifact(self):
        workflow = (
            ROOT / ".github" / "workflows" / "publish.yml"
        ).read_text(encoding="utf-8")
        self.assertIn("actions/upload-artifact@", workflow)
        for filename in (
            "extension.yaml",
            "Washabi.Playnite.dll",
            "Playnite.SDK.dll",
        ):
            self.assertIn(
                f"playnite/bin/Release/net462/{filename}",
                workflow,
            )


if __name__ == "__main__":
    unittest.main()
