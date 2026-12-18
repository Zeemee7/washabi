using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using System.Threading.Tasks;
using Playnite.SDK;
using Playnite.SDK.Data;
using Playnite.SDK.Events;
using Playnite.SDK.Plugins;

namespace Washabi.Playnite
{
    public class WashabiPlugin : GenericPlugin
    {
        private const string DefaultRepository = "Zeemee7/washabi";
        private const string DefaultBranch = "main";

        private readonly ILogger logger;

        public override Guid Id { get; } = Guid.Parse("a6084ec8-32aa-44ea-b226-634e2058a5b6");

        public WashabiPlugin(IPlayniteAPI api) : base(api)
        {
            logger = LogManager.GetLogger();
        }

        public override void OnLibraryUpdated(OnLibraryUpdatedEventArgs args)
        {
            Task.Run(() => SyncLibraryAsync(false));
        }

        public override IEnumerable<MainMenuItem> GetMainMenuItems(GetMainMenuItemsArgs args)
        {
            yield return new MainMenuItem
            {
                Description = "Sync library to washabi",
                MenuSection = "@",
                Action = _ => Task.Run(() => SyncLibraryAsync(true))
            };

            yield return new MainMenuItem
            {
                Description = "Export library for washabi",
                MenuSection = "@",
                Action = _ => StartExport()
            };
        }

        private void StartExport()
        {
            var targetPath = PlayniteApi.Dialogs.SaveFile("JSON|*.json");
            if (string.IsNullOrEmpty(targetPath))
            {
                return;
            }

            Task.Run(() => ExportLibrary(targetPath));
        }

        private async Task SyncLibraryAsync(bool showResult)
        {
            var tempDirectory = CreateTempDirectory();
            try
            {
                var config = LoadConfig();
                Directory.CreateDirectory(tempDirectory);

                var exporter = new LibraryExporter(PlayniteApi, logger);
                var bundle = exporter.BuildBundle(tempDirectory);
                using (var github = new GitHubClient(config.Repository, config.Branch, config.GetToken().Trim()))
                {
                    await github.SendImportAsync(exporter.GetImportFiles(bundle)).ConfigureAwait(false);
                }

                var message = string.Format("Sent {0} games to {1}.", bundle.GameCount, config.Repository);
                Log(message, null);
                if (showResult)
                {
                    ShowMessage(message);
                }
            }
            catch (Exception ex)
            {
                Log("Sync failed: " + ex.Message, ex);
                if (showResult)
                {
                    ShowMessage("washabi sync failed: " + ex.Message);
                }
            }
            finally
            {
                DeleteTempDirectory(tempDirectory);
            }
        }

        private void ExportLibrary(string targetPath)
        {
            var tempDirectory = CreateTempDirectory();
            try
            {
                Directory.CreateDirectory(tempDirectory);
                var exporter = new LibraryExporter(PlayniteApi, logger);
                var bundle = exporter.BuildBundle(tempDirectory);
                exporter.CopyExportTo(bundle, targetPath);

                var message = string.Format("Exported {0} games for washabi.", bundle.GameCount);
                Log(message, null);
                ShowMessage(message);
            }
            catch (Exception ex)
            {
                Log("Export failed: " + ex.Message, ex);
                ShowMessage("washabi export failed: " + ex.Message);
            }
            finally
            {
                DeleteTempDirectory(tempDirectory);
            }
        }

        private WashabiConfig LoadConfig()
        {
            var userConfigPath = Path.Combine(GetPluginUserDataPath(), "config.json");
            var legacyConfigPath = Path.Combine(
                Path.GetDirectoryName(typeof(WashabiPlugin).Assembly.Location),
                "config.json"
            );
            var configPath = File.Exists(userConfigPath) ? userConfigPath : legacyConfigPath;
            if (!File.Exists(configPath))
            {
                throw new InvalidOperationException(
                    "Missing config.json in " + Path.GetDirectoryName(userConfigPath) + "."
                );
            }

            var config = Serialization.FromJson<WashabiConfig>(
                File.ReadAllText(configPath, Encoding.UTF8)
            );
            if (config == null)
            {
                throw new InvalidOperationException("config.json is empty.");
            }

            if (string.IsNullOrWhiteSpace(config.GetToken()))
            {
                throw new InvalidOperationException("config.json must contain githubToken.");
            }

            config.Repository = string.IsNullOrWhiteSpace(config.Repository)
                ? DefaultRepository
                : config.Repository.Trim();
            config.Branch = string.IsNullOrWhiteSpace(config.Branch)
                ? DefaultBranch
                : config.Branch.Trim();
            return config;
        }

        private void ShowMessage(string message)
        {
            PlayniteApi.MainView.UIDispatcher.Invoke(
                new Action(() => PlayniteApi.Dialogs.ShowMessage(message))
            );
        }

        private void Log(string message, Exception exception)
        {
            if (exception != null)
            {
                logger.Error(exception, message);
            }
            else
            {
                logger.Info(message);
            }

            try
            {
                var logPath = Path.Combine(GetPluginUserDataPath(), "sync.log");
                var line = DateTime.Now.ToString("o") + " " + message;
                if (exception != null)
                {
                    line += " " + exception;
                }
                File.AppendAllText(logPath, line + Environment.NewLine, new UTF8Encoding(false));
            }
            catch
            {
                // Logging must never break the library update.
            }
        }

        private static string CreateTempDirectory()
        {
            return Path.Combine(
                Path.GetTempPath(),
                "washabi-" + Guid.NewGuid().ToString("N")
            );
        }

        private static void DeleteTempDirectory(string directory)
        {
            try
            {
                if (Directory.Exists(directory))
                {
                    Directory.Delete(directory, true);
                }
            }
            catch
            {
                // Temporary cleanup failure is not worth surfacing.
            }
        }
    }
}
