import json
import re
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
        self.assertRegex(manifest["Version"], r"^\d+(\.\d+){1,3}$")
        self.assertEqual(manifest["Name"], "Washabi Sync")
        self.assertEqual(manifest["Author"], "Simon Erhardt")
        self.assertEqual(manifest["Icon"], "logo.png")

    def test_plugin_logo_is_a_png(self):
        logo = (PLUGIN_DIR / "logo.png").read_bytes()
        self.assertTrue(logo.startswith(b"\x89PNG\r\n\x1a\n"))

    def test_plugin_provides_settings_in_playnite_ui(self):
        plugin = (PLUGIN_DIR / "WashabiPlugin.cs").read_text(encoding="utf-8")
        settings = (PLUGIN_DIR / "WashabiSettings.cs").read_text(encoding="utf-8")
        view = (PLUGIN_DIR / "WashabiSettingsView.cs").read_text(encoding="utf-8")
        project = (PLUGIN_DIR / "Washabi.Playnite.csproj").read_text(
            encoding="utf-8"
        )
        self.assertIn("HasSettings = true", plugin)
        self.assertIn("GetSettings", plugin)
        self.assertIn("GetSettingsView", plugin)
        self.assertIn("LoadPluginSettings", settings)
        self.assertIn("SavePluginSettings", settings)
        self.assertIn("ISettings", settings)
        self.assertIn("UserControl", view)
        self.assertIn("logo.png", project)

    def test_powershell_script_extension_is_removed(self):
        self.assertEqual(list(PLUGIN_DIR.glob("*.psm1")), [])
        self.assertFalse((PLUGIN_DIR / "ExportWashabi.psm1").exists())

    def test_plugin_project_uses_playnite_sdk_and_library_event(self):
        project = (PLUGIN_DIR / "Washabi.Playnite.csproj").read_text(encoding="utf-8")
        source = (PLUGIN_DIR / "WashabiPlugin.cs").read_text(encoding="utf-8")
        self.assertIn("PlayniteSDK", project)
        self.assertIn("GenericPlugin", source)
        self.assertIn("OnLibraryUpdated", source)

    def test_plugin_uses_playnite_logging_notifications_and_status_bar(self):
        plugin = (PLUGIN_DIR / "WashabiPlugin.cs").read_text(encoding="utf-8")
        status_bar = (PLUGIN_DIR / "PlayniteStatusBar.cs").read_text(
            encoding="utf-8"
        )
        self.assertIn("LogManager.GetLogger()", plugin)
        self.assertNotIn("sync.log", plugin)
        self.assertNotIn("File.AppendAllText", plugin)
        self.assertIn("PlayniteApi.Notifications.Add", plugin)
        self.assertIn("NotificationType.Error", plugin)
        self.assertNotIn("Dialogs.", plugin)
        self.assertNotIn("ShowMessage", plugin)
        self.assertNotIn("ActivateGlobalProgress", plugin)
        self.assertIn("Synced {0}/{1} games to Washabi", status_bar)
        self.assertIn("ProgressStatus", status_bar)
        self.assertIn("ProgressActive", status_bar)

    def test_config_example_has_server_url_and_sync_token(self):
        config = json.loads(
            (PLUGIN_DIR / "config.example.json").read_text(encoding="utf-8")
        )
        self.assertIn("serverUrl", config)
        self.assertIn("syncToken", config)
        self.assertNotIn("githubToken", config)

    def test_plugin_syncs_over_http_with_zip_upload(self):
        plugin = (PLUGIN_DIR / "WashabiPlugin.cs").read_text(encoding="utf-8")
        client = (PLUGIN_DIR / "WashabiClient.cs").read_text(encoding="utf-8")
        exporter = (PLUGIN_DIR / "LibraryExporter.cs").read_text(encoding="utf-8")
        config = (PLUGIN_DIR / "WashabiConfig.cs").read_text(encoding="utf-8")
        project = (PLUGIN_DIR / "Washabi.Playnite.csproj").read_text(
            encoding="utf-8"
        )
        self.assertIn("serverUrl", config)
        self.assertIn("syncToken", config)
        self.assertIn("ZipFile.CreateFromDirectory", plugin)
        self.assertIn("GetLibraryAsync", plugin)
        self.assertIn("SendGamesAsync", plugin)
        self.assertIn("SendReconcileAsync", plugin)
        self.assertIn("UploadBatchSize", plugin)
        self.assertIn("Id = game.Id.ToString()", exporter)
        self.assertIn("PrepareGames", exporter)
        self.assertIn("SourceLibraries", exporter)
        self.assertIn("CriticScore", exporter)
        self.assertIn("StoreLinks", exporter)
        self.assertIn("CompletionStatus", exporter)
        self.assertIn("Categories", exporter)
        self.assertIn("MetadataHash", exporter)
        duplicate_hider = (PLUGIN_DIR / "DuplicateHiderIntegration.cs").read_text(
            encoding="utf-8"
        )
        metadata = (PLUGIN_DIR / "GameMetadata.cs").read_text(encoding="utf-8")
        self.assertIn("DuplicateHider", duplicate_hider)
        self.assertIn("GuidToCopies", duplicate_hider)
        self.assertIn("Hidden", exporter)
        export = (PLUGIN_DIR / "PlayniteExport.cs").read_text(encoding="utf-8")
        self.assertIn("SourceLibraries", export)
        self.assertIn("CriticScore", export)
        self.assertIn("Added", export)
        self.assertIn("StoreLinks", export)
        self.assertIn("CompletionStatus", export)
        self.assertIn("Categories", export)
        self.assertIn("MetadataHash", export)
        self.assertIn("MetadataHash", plugin)
        self.assertIn("metadataHash", export)
        self.assertIn("missingMetadata", export)
        self.assertIn("ComputeMetadataHash", metadata)
        self.assertIn("washabi-metadata-v2", metadata)
        self.assertIn("NormalizeCategories", metadata)
        self.assertIn("NormalizeStoreLinks", metadata)
        self.assertIn("HttpMethod.Post", client)
        self.assertIn("/api/sync/library", client)
        self.assertIn("/api/sync/games", client)
        self.assertIn("/api/sync/reconcile", client)
        self.assertIn("application/zip", client)
        self.assertIn("X-Washabi-Sync-Api-Version", client)
        self.assertIn("SyncApiVersion", client)
        self.assertIn("System.IO.Compression", project)
        self.assertFalse((PLUGIN_DIR / "GitHubClient.cs").exists())

    def test_plugin_checks_sync_api_compatibility_before_syncing(self):
        server = (ROOT / "scripts" / "server.py").read_text(encoding="utf-8")
        client = (PLUGIN_DIR / "WashabiClient.cs").read_text(encoding="utf-8")
        export = (PLUGIN_DIR / "PlayniteExport.cs").read_text(encoding="utf-8")
        plugin = (PLUGIN_DIR / "WashabiPlugin.cs").read_text(encoding="utf-8")

        server_version = re.search(
            r"^SYNC_API_VERSION = (\d+)$", server, re.MULTILINE
        )
        plugin_version = re.search(
            r"const int SyncApiVersion = (\d+);", client
        )
        self.assertIsNotNone(server_version)
        self.assertIsNotNone(plugin_version)
        self.assertEqual(server_version.group(1), plugin_version.group(1))
        server_header = re.search(
            r'^SYNC_API_VERSION_HEADER = "([^"]+)"$', server, re.MULTILINE
        )
        self.assertIsNotNone(server_header)
        self.assertIn(f'"{server_header.group(1)}"', client)

        self.assertIn('[SerializationPropertyName("syncApiVersion")]', export)
        self.assertIn("EnsureCompatibleServer", plugin)
        self.assertIn("not compatible with this plugin", plugin)
        self.assertIn("NotificationType.Error", plugin)
        self.assertNotIn("Dialogs.", plugin)

        snapshot_index = plugin.index("GetLibraryAsync")
        check_index = plugin.index("EnsureCompatibleServer(snapshot")
        prepare_index = plugin.index("PrepareGames")
        upload_index = plugin.index("SendGamesAsync")
        self.assertLess(snapshot_index, check_index)
        self.assertLess(check_index, prepare_index)
        self.assertLess(prepare_index, upload_index)
        self.assertLess(check_index, plugin.index("SendReconcileAsync"))

    def test_publish_workflow_publishes_commit_image_for_release(self):
        workflow = (
            ROOT / ".github" / "workflows" / "publish.yml"
        ).read_text(encoding="utf-8")
        self.assertIn("ghcr.io/zeemee7/washabi:${{ github.sha }}", workflow)
        self.assertNotIn("actions/upload-artifact@", workflow)
        self.assertNotIn("import/playnite-export.json", workflow)
        self.assertNotIn("packages: write\n  contents: write", workflow)

    def test_publish_workflow_builds_playnite_plugin(self):
        workflow = (
            ROOT / ".github" / "workflows" / "publish.yml"
        ).read_text(encoding="utf-8")
        self.assertIn("actions/setup-dotnet@", workflow)
        self.assertIn("dotnet build playnite/Washabi.Playnite.csproj", workflow)
        self.assertIn("--configuration Release", workflow)

    def test_dockerfile_runs_washabi_server_with_data_volume(self):
        dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
        self.assertIn("scripts/server.py", dockerfile)
        self.assertIn("/app/data", dockerfile)
        self.assertIn("VOLUME", dockerfile)
        self.assertIn("WASHABI_DATA_DIR", dockerfile)
        self.assertIn("ARG WASHABI_VERSION=dev", dockerfile)
        self.assertIn("WASHABI_VERSION=${WASHABI_VERSION}", dockerfile)

    def test_release_workflow_packages_plugin_and_creates_release(self):
        workflow = (
            ROOT / ".github" / "workflows" / "release.yml"
        ).read_text(encoding="utf-8")
        self.assertRegex(workflow, r"tags:\s*\n\s*-\s*\"\[0-9\]\*\"")
        self.assertIn("gh release create", workflow)
        self.assertIn("--generate-notes", workflow)
        self.assertIn("scripts/plugin_release.py stamp-manifest", workflow)
        self.assertIn("ghcr.io/zeemee7/washabi", workflow)
        self.assertIn("docker/build-push-action@", workflow)
        self.assertIn("ghcr.io/zeemee7/washabi:${{ github.ref_name }}", workflow)
        self.assertIn("WASHABI_VERSION=${{ github.ref_name }}", workflow)
        self.assertNotIn("imagetools create", workflow)
        for filename in (
            "extension.yaml",
            "logo.png",
            "Washabi.Playnite.dll",
        ):
            self.assertIn(filename, workflow)
        self.assertIn('-p:FileVersion="$GITHUB_REF_NAME"', workflow)
        self.assertNotIn("Playnite.SDK.dll", workflow)
        self.assertRegex(
            workflow,
            r"washabi-playnite-plugin-\$\{?GITHUB_REF_NAME\}?\.zip",
        )


if __name__ == "__main__":
    unittest.main()
