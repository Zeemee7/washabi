using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading.Tasks;
using System.Windows.Controls;
using Playnite.SDK;
using Playnite.SDK.Data;
using Playnite.SDK.Events;
using Playnite.SDK.Models;
using Playnite.SDK.Plugins;

namespace Washabi.Playnite
{
    public class WashabiPlugin : GenericPlugin
    {
        private const int UploadBatchSize = 25;

        private readonly ILogger logger;
        private readonly WashabiSettings settings;

        public override Guid Id { get; } = Guid.Parse("a6084ec8-32aa-44ea-b226-634e2058a5b6");

        public WashabiPlugin(IPlayniteAPI api) : base(api)
        {
            logger = LogManager.GetLogger();
            settings = new WashabiSettings(this);
            Properties = new GenericPluginProperties
            {
                HasSettings = true
            };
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
        }

        public override ISettings GetSettings(bool firstRunSettings)
        {
            return settings;
        }

        public override UserControl GetSettingsView(bool firstRunSettings)
        {
            return new WashabiSettingsView();
        }

        private async Task SyncLibraryAsync(bool showResult)
        {
            var tempDirectory = CreateTempDirectory();
            try
            {
                var serverUrl = settings.GetServerUrl();
                var token = settings.GetToken();
                if (string.IsNullOrWhiteSpace(token))
                {
                    throw new InvalidOperationException(
                        "Sync token is not configured. Configure it in Playnite's settings for Washabi Sync."
                    );
                }

                using (var client = new WashabiClient(serverUrl, token))
                {
                    var exporter = new LibraryExporter(PlayniteApi, logger);
                    var preparedGames = exporter.PrepareGames();
                    var snapshot = await client
                        .GetLibraryAsync()
                        .ConfigureAwait(false);
                    var existingByPlayniteId = new Dictionary<string, LibraryGameIdentity>(
                        StringComparer.OrdinalIgnoreCase
                    );
                    var legacyByTitle = new Dictionary<string, Queue<LibraryGameIdentity>>();
                    foreach (var entry in snapshot.Games ?? new List<LibraryGameIdentity>())
                    {
                        if (!string.IsNullOrWhiteSpace(entry.PlayniteId))
                        {
                            var playniteId = entry.PlayniteId.Trim();
                            if (!existingByPlayniteId.ContainsKey(playniteId))
                            {
                                existingByPlayniteId.Add(playniteId, entry);
                            }
                        }
                        else
                        {
                            var title = NormalizeTitle(entry.Title);
                            Queue<LibraryGameIdentity> queue;
                            if (!legacyByTitle.TryGetValue(title, out queue))
                            {
                                queue = new Queue<LibraryGameIdentity>();
                                legacyByTitle.Add(title, queue);
                            }
                            queue.Enqueue(entry);
                        }
                    }

                    var gamesToUpload = new List<PreparedGame>();
                    var identities = new List<ReconcileGame>();
                    foreach (var prepared in preparedGames)
                    {
                        var game = prepared.Game;
                        identities.Add(
                            new ReconcileGame
                            {
                                Id = game.Id.ToString(),
                                Name = prepared.Title
                            }
                        );

                        LibraryGameIdentity existing;
                        existingByPlayniteId.TryGetValue(
                            game.Id.ToString(),
                            out existing
                        );
                        if (existing == null)
                        {
                            Queue<LibraryGameIdentity> legacy;
                            if (
                                legacyByTitle.TryGetValue(
                                    NormalizeTitle(prepared.Title),
                                    out legacy
                                ) && legacy.Count > 0
                            )
                            {
                                existing = legacy.Dequeue();
                            }
                        }

                        if (existing == null)
                        {
                            gamesToUpload.Add(prepared);
                            continue;
                        }

                        var hashMatches =
                            !string.IsNullOrWhiteSpace(existing.MetadataHash)
                            && string.Equals(
                                existing.MetadataHash,
                                prepared.MetadataHash,
                                StringComparison.OrdinalIgnoreCase
                            );
                        var hasPlayniteId =
                            !string.IsNullOrWhiteSpace(existing.PlayniteId);
                        if (existing.MissingMetadata || !hashMatches || !hasPlayniteId)
                        {
                            gamesToUpload.Add(prepared);
                        }
                    }

                    var addedCount = 0;
                    var updatedCount = 0;
                    for (var offset = 0; offset < gamesToUpload.Count; offset += UploadBatchSize)
                    {
                        var batch = gamesToUpload.GetRange(
                            offset,
                            Math.Min(UploadBatchSize, gamesToUpload.Count - offset)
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
                        if (addResult != null && addResult.Updated != null)
                        {
                            updatedCount += addResult.Updated.Count;
                        }
                    }

                    var result = await client
                        .SendReconcileAsync(identities)
                        .ConfigureAwait(false);
                    var total = result != null ? result.Total : identities.Count;
                    var changes = addedCount + updatedCount;
                    var message = changes > 0
                        ? string.Format(
                            "Synchronized {0} games with {1} ({2} added, {3} updated).",
                            total,
                            serverUrl,
                            addedCount,
                            updatedCount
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
