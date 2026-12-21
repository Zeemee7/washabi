using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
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
        private const string ErrorNotificationId = "washabi-sync-error";
        private const string ResultNotificationId = "washabi-sync-result";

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

        private async Task SyncLibraryAsync(bool notifyResult)
        {
            var tempDirectory = CreateTempDirectory();
            var statusBar = new PlayniteStatusBar(PlayniteApi, logger);
            logger.Info("Starting Washabi sync.");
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
                    var snapshot = await client
                        .GetLibraryAsync()
                        .ConfigureAwait(false);
                    EnsureCompatibleServer(snapshot, serverUrl);
                    var exporter = new LibraryExporter(PlayniteApi, logger);
                    var preparedGames = exporter.PrepareGames();
                    var total = preparedGames.Count;
                    statusBar.ShowProgress(0, total);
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

                    var alreadySynced = total - gamesToUpload.Count;
                    statusBar.ShowProgress(alreadySynced, total);

                    var addedCount = 0;
                    var updatedCount = 0;
                    var uploadedCount = 0;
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
                        uploadedCount += batch.Count;
                        logger.Info(
                            string.Format(
                                "Uploaded {0}/{1} games to {2}.",
                                uploadedCount,
                                gamesToUpload.Count,
                                serverUrl
                            )
                        );
                        statusBar.ShowProgress(alreadySynced + uploadedCount, total);
                    }

                    var result = await client
                        .SendReconcileAsync(identities)
                        .ConfigureAwait(false);
                    var reconciledTotal = result != null ? result.Total : identities.Count;
                    statusBar.ShowProgress(reconciledTotal, reconciledTotal);
                    var changes = addedCount + updatedCount;
                    var message = changes > 0
                        ? string.Format(
                            "Synchronized {0} games with {1} ({2} added, {3} updated).",
                            reconciledTotal,
                            serverUrl,
                            addedCount,
                            updatedCount
                        )
                        : string.Format(
                            "Synchronized {0} games with {1}.",
                            reconciledTotal,
                            serverUrl
                        );
                    logger.Info(message);
                    ClearErrorNotification();
                    if (notifyResult)
                    {
                        Notify(ResultNotificationId, message, NotificationType.Info);
                    }
                }
            }
            catch (Exception ex)
            {
                logger.Error(ex, "Washabi sync failed.");
                Notify(
                    ErrorNotificationId,
                    "Washabi sync failed: " + ex.Message,
                    NotificationType.Error
                );
            }
            finally
            {
                statusBar.Hide();
                DeleteTempDirectory(tempDirectory);
            }
        }

        private static void EnsureCompatibleServer(
            LibrarySnapshot snapshot,
            string serverUrl
        )
        {
            var expected = WashabiClient.SyncApiVersion;
            if (snapshot != null && snapshot.SyncApiVersion == expected)
            {
                return;
            }

            var actual = snapshot != null && snapshot.SyncApiVersion > 0
                ? snapshot.SyncApiVersion.ToString()
                : "unknown";
            throw new InvalidOperationException(
                string.Format(
                    "The Washabi server at {0} is not compatible with this plugin " +
                    "(server sync API version: {1}, plugin expects: {2}). " +
                    "Update the plugin or the server.",
                    serverUrl,
                    actual,
                    expected
                )
            );
        }

        private static string NormalizeTitle(string title)
        {
            return Regex.Replace(title ?? string.Empty, @"\s+", " ").Trim().ToLowerInvariant();
        }

        private void Notify(string id, string message, NotificationType type)
        {
            try
            {
                PlayniteApi.Notifications.Remove(id);
                PlayniteApi.Notifications.Add(id, message, type);
            }
            catch (Exception ex)
            {
                logger.Warn(ex, "Could not show Washabi notification.");
            }
        }

        private void ClearErrorNotification()
        {
            try
            {
                PlayniteApi.Notifications.Remove(ErrorNotificationId);
            }
            catch (Exception ex)
            {
                logger.Warn(ex, "Could not dismiss Washabi notification.");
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
