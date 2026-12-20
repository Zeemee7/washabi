using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using Playnite.SDK;
using Playnite.SDK.Data;
using Playnite.SDK.Models;
using Playnite.SDK.Plugins;

namespace Washabi.Playnite
{
    internal sealed class LibraryExporter
    {
        private readonly IPlayniteAPI api;
        private readonly ILogger logger;

        public LibraryExporter(IPlayniteAPI api, ILogger logger)
        {
            this.api = api;
            this.logger = logger;
        }

        public List<PreparedGame> PrepareGames()
        {
            var prepared = new List<PreparedGame>();
            var processed = new HashSet<Guid>();
            var duplicateGroups = DuplicateHiderIntegration.GetCopyGroups(api, logger);

            if (duplicateGroups != null)
            {
                foreach (var entry in duplicateGroups)
                {
                    var group = entry.Value;
                    if (group == null || group.Count == 0 || processed.Contains(entry.Key))
                    {
                        continue;
                    }
                    if (group.Any(game => processed.Contains(game.Id)))
                    {
                        continue;
                    }

                    foreach (var member in group)
                    {
                        processed.Add(member.Id);
                    }

                    var canonical = group.FirstOrDefault(game => !game.Hidden);
                    if (canonical == null)
                    {
                        continue;
                    }

                    var sourceLibraries = new List<string>();
                    foreach (var member in group)
                    {
                        sourceLibraries.Add(GetSourceLibraryName(member));
                    }
                    prepared.Add(CreatePreparedGame(canonical, sourceLibraries));
                }
            }

            foreach (var game in api.Database.Games)
            {
                if (processed.Contains(game.Id))
                {
                    continue;
                }
                processed.Add(game.Id);
                if (game.Hidden)
                {
                    continue;
                }

                prepared.Add(
                    CreatePreparedGame(
                        game,
                        new List<string> { GetSourceLibraryName(game) }
                    )
                );
            }

            return prepared;
        }

        public ExportBundle BuildBundle(
            string destination,
            IEnumerable<PreparedGame> sourceGames
        )
        {
            var thumbnailDirectory = Path.Combine(destination, "thumbnails");
            Directory.CreateDirectory(thumbnailDirectory);

            var games = new List<PlayniteExportGame>();
            foreach (var game in sourceGames)
            {
                games.Add(ExportGame(game, thumbnailDirectory));
            }

            var export = new PlayniteExport { Games = games };
            var exportPath = Path.Combine(destination, "playnite-export.json");
            File.WriteAllText(
                exportPath,
                Serialization.ToJson(export),
                new UTF8Encoding(false)
            );

            return new ExportBundle
            {
                ExportPath = exportPath,
                ThumbnailDirectory = thumbnailDirectory,
                GameCount = games.Count
            };
        }

        private PreparedGame CreatePreparedGame(
            Game game,
            IEnumerable<string> sourceLibraries
        )
        {
            var title = GameMetadata.PlainText(game.Name);
            var description = GameMetadata.PlainText(game.Description);
            var year = GetReleaseYear(game);
            var libraries = GameMetadata.NormalizeSourceLibraries(sourceLibraries);
            var criticScore = game.CriticScore;
            var added = FormatAdded(game.Added);
            var storeLinks = GameMetadata.NormalizeStoreLinks(
                ExtractStoreLinks(game)
            );
            var completionStatus = ExtractCompletionStatus(game);
            var categories = GameMetadata.NormalizeCategories(
                ExtractCategories(game)
            );
            var metadataHash = GameMetadata.ComputeMetadataHash(
                title,
                description,
                year,
                libraries,
                GetThumbnailFingerprint(game),
                criticScore,
                added,
                storeLinks,
                completionStatus,
                categories
            );

            return new PreparedGame
            {
                Game = game,
                Title = title,
                Description = description,
                Year = year,
                SourceLibraries = libraries,
                CriticScore = criticScore,
                Added = added,
                StoreLinks = storeLinks,
                CompletionStatus = completionStatus,
                Categories = categories,
                MetadataHash = metadataHash
            };
        }

        private PlayniteExportGame ExportGame(
            PreparedGame prepared,
            string thumbnailDirectory
        )
        {
            var game = prepared.Game;
            return new PlayniteExportGame
            {
                Id = game.Id.ToString(),
                Name = prepared.Title,
                Description = prepared.Description,
                ReleaseDate = FormatReleaseDate(game.ReleaseDate),
                SourceLibraries = prepared.SourceLibraries,
                CriticScore = prepared.CriticScore,
                Added = prepared.Added,
                StoreLinks = prepared.StoreLinks,
                CompletionStatus = prepared.CompletionStatus,
                Categories = prepared.Categories,
                Thumbnail = ExportThumbnail(game, thumbnailDirectory),
                MetadataHash = prepared.MetadataHash
            };
        }

        private static string FormatAdded(DateTime? added)
        {
            if (!added.HasValue || added.Value.Year < 1900)
            {
                return null;
            }

            var value = added.Value;
            var utc = value.Kind == DateTimeKind.Utc
                ? value
                : value.ToUniversalTime();
            return utc.ToString(
                "yyyy-MM-ddTHH:mm:ssZ",
                CultureInfo.InvariantCulture
            );
        }

        private static IEnumerable<StoreLinkExport> ExtractStoreLinks(Game game)
        {
            var links = new List<StoreLinkExport>();
            if (game.Links != null)
            {
                foreach (var link in game.Links)
                {
                    if (link == null)
                    {
                        continue;
                    }
                    links.Add(
                        new StoreLinkExport
                        {
                            Name = link.Name,
                            Url = link.Url
                        }
                    );
                }
            }
            return links;
        }

        private static string ExtractCompletionStatus(Game game)
        {
            if (game.CompletionStatus == null)
            {
                return null;
            }
            var name = GameMetadata.PlainText(game.CompletionStatus.Name);
            return name.Length > 0 ? name : null;
        }

        private static IEnumerable<string> ExtractCategories(Game game)
        {
            var categories = new List<string>();
            if (game.Categories != null)
            {
                foreach (var category in game.Categories)
                {
                    if (category != null)
                    {
                        categories.Add(category.Name);
                    }
                }
            }
            return categories;
        }

        private static int? GetReleaseYear(Game game)
        {
            if (!game.ReleaseDate.HasValue || game.ReleaseDate.Value.Year <= 0)
            {
                return null;
            }
            return game.ReleaseDate.Value.Year;
        }

        private static string FormatReleaseDate(ReleaseDate? releaseDate)
        {
            if (!releaseDate.HasValue || releaseDate.Value.Year <= 0)
            {
                return null;
            }

            var value = releaseDate.Value;
            if (value.Month.HasValue && value.Day.HasValue)
            {
                return string.Format("{0:D4}-{1:D2}-{2:D2}", value.Year, value.Month.Value, value.Day.Value);
            }
            if (value.Month.HasValue)
            {
                return string.Format("{0:D4}-{1:D2}", value.Year, value.Month.Value);
            }
            return string.Format("{0:D4}", value.Year);
        }

        private string GetSourceLibraryName(Game game)
        {
            if (game.Source != null && !string.IsNullOrWhiteSpace(game.Source.Name))
            {
                return game.Source.Name;
            }

            if (game.PluginId != Guid.Empty)
            {
                var plugin = api.Addons.Plugins.FirstOrDefault(
                    candidate => candidate.Id == game.PluginId
                ) as LibraryPlugin;
                if (plugin != null && !string.IsNullOrWhiteSpace(plugin.Name))
                {
                    return plugin.Name;
                }
            }

            return "Playnite";
        }

        private string GetThumbnailFingerprint(Game game)
        {
            if (string.IsNullOrWhiteSpace(game.CoverImage))
            {
                return "missing";
            }

            var coverValue = game.CoverImage.Trim();
            if (coverValue.StartsWith("http://", StringComparison.OrdinalIgnoreCase) ||
                coverValue.StartsWith("https://", StringComparison.OrdinalIgnoreCase) ||
                coverValue.StartsWith("data:image/", StringComparison.OrdinalIgnoreCase))
            {
                return "url:" + coverValue;
            }

            var coverPath = ResolveLocalCover(coverValue);
            if (coverPath == null)
            {
                return "missing";
            }
            return GameMetadata.HashFile(coverPath);
        }

        private string ExportThumbnail(Game game, string thumbnailDirectory)
        {
            if (string.IsNullOrWhiteSpace(game.CoverImage))
            {
                return null;
            }

            var coverValue = game.CoverImage.Trim();
            if (coverValue.StartsWith("http://", StringComparison.OrdinalIgnoreCase) ||
                coverValue.StartsWith("https://", StringComparison.OrdinalIgnoreCase) ||
                coverValue.StartsWith("data:image/", StringComparison.OrdinalIgnoreCase))
            {
                return coverValue;
            }

            var coverPath = ResolveLocalCover(coverValue);
            if (coverPath == null)
            {
                return null;
            }

            var extension = Path.GetExtension(coverPath).ToLowerInvariant();
            if (string.IsNullOrEmpty(extension))
            {
                extension = ".jpg";
            }

            var fileName = game.Id.ToString() + extension;
            try
            {
                File.Copy(coverPath, Path.Combine(thumbnailDirectory, fileName), true);
                return "thumbnails/" + fileName;
            }
            catch (Exception ex)
            {
                logger.Warn(ex, "Could not copy cover for '" + game.Name + "'.");
                return null;
            }
        }

        private string ResolveLocalCover(string coverValue)
        {
            string coverPath = null;
            try
            {
                coverPath = api.Database.GetFullFilePath(coverValue);
            }
            catch
            {
                coverPath = null;
            }

            if (string.IsNullOrEmpty(coverPath) || !File.Exists(coverPath))
            {
                coverPath = File.Exists(coverValue) ? coverValue : null;
            }

            return coverPath;
        }
    }
}
