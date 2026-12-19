using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading.Tasks;
using Playnite.SDK;
using Playnite.SDK.Data;
using Playnite.SDK.Events;
using Playnite.SDK.Models;
using Playnite.SDK.Plugins;

namespace Washabi.Playnite
{
    public class WashabiPlugin : GenericPlugin
    {
        private const string DefaultServerUrl = "https://games.simon-erhardt.de";
        private const int UploadBatchSize = 25;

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
                Description = "Sync library to Washabi",
                MenuSection = "@",
                Action = _ => Task.Run(() => SyncLibraryAsync(true))
            };

            yield return new MainMenuItem
            {
                Description = "Export library for Washabi",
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
                var serverUrl = config.GetServerUrl();
                using (var client = new WashabiClient(serverUrl, config.GetToken().Trim()))
                {
                    var snapshot = await client
                        .GetLibraryAsync()
                        .ConfigureAwait(false);
                    var existingIds = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
                    var legacyTitles = new List<string>();
                    foreach (var entry in snapshot.Games ?? new List<LibraryGameIdentity>())
                    {
                        if (!string.IsNullOrWhiteSpace(entry.PlayniteId))
                        {
                            existingIds.Add(entry.PlayniteId.Trim());
                        }
                        else
                        {
                            legacyTitles.Add(NormalizeTitle(entry.Title));
                        }
                    }

                    var missingGames = new List<Game>();
                    var identities = new List<ReconcileGame>();
                    foreach (var game in PlayniteApi.Database.Games)
                    {
                        var gameId = game.Id.ToString();
                        identities.Add(new ReconcileGame { Id = gameId, Name = game.Name });
                        if (existingIds.Contains(gameId))
                        {
                            continue;
                        }

                        var title = NormalizeTitle(game.Name);
                        var legacyIndex = legacyTitles.IndexOf(title);
                        if (legacyIndex >= 0)
                        {
                            legacyTitles.RemoveAt(legacyIndex);
                            continue;
                        }
                        missingGames.Add(game);
                    }

                    var exporter = new LibraryExporter(PlayniteApi, logger);
                    var addedCount = 0;
                    for (var offset = 0; offset < missingGames.Count; offset += UploadBatchSize)
                    {
                        var batch = missingGames.GetRange(
                            offset,
                            Math.Min(UploadBatchSize, missingGames.Count - offset)
                        );
                        var batchDirectory = Path.Combine(
                            tempDirectory,
                            "batch-" + offset
                        );
                        var bundleDirectory = Path.Combine(batchDirectory, "bundle");
                        var archivePath = Path.Combine(batchDirectory, "washabi-sync.zip");
                        Directory.CreateDirectory(bundleDirectory);

                        exporter.BuildBundle(bundleDirectory, batch);
                        ZipFile.CreateFromDirectory(
                            bundleDirectory,
                            archivePath,
                            CompressionLevel.Optimal,
                            false
                        );

                        var addResult = await client
                            .SendGamesAsync(archivePath)
                            .ConfigureAwait(false);
                        if (addResult != null && addResult.Added != null)
                        {
                            addedCount += addResult.Added.Count;
                        }
                    }

                    var result = await client
                        .SendReconcileAsync(identities)
                        .ConfigureAwait(false);
                    var total = result != null ? result.Total : identities.Count;
                    var message = addedCount > 0
                        ? string.Format(
                            "Synchronized {0} games with {1} ({2} new).",
                            total,
                            serverUrl,
                            addedCount
                        )
                        : string.Format(
                            "Synchronized {0} games with {1}.",
                            total,
                            serverUrl
                        );
                    Log(message, null);
                    if (showResult)
                    {
                        ShowMessage(message);
                    }
                }
            }
            catch (Exception ex)
            {
                Log("Sync failed: " + ex.Message, ex);
                if (showResult)
                {
                    ShowMessage("Washabi sync failed: " + ex.Message);
                }
            }
            finally
            {
                DeleteTempDirectory(tempDirectory);
            }
        }

        private static string NormalizeTitle(string title)
        {
            return Regex.Replace(title ?? string.Empty, @"\s+", " ").Trim().ToLowerInvariant();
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

                var message = string.Format("Exported {0} games for Washabi.", bundle.GameCount);
                Log(message, null);
                ShowMessage(message);
            }
            catch (Exception ex)
            {
                Log("Export failed: " + ex.Message, ex);
                ShowMessage("Washabi export failed: " + ex.Message);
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
                throw new InvalidOperationException("config.json must contain syncToken.");
            }

            config.ServerUrl = string.IsNullOrWhiteSpace(config.GetServerUrl())
                ? DefaultServerUrl
                : config.GetServerUrl().Trim();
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
