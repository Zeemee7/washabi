using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using Playnite.SDK;
using Playnite.SDK.Data;
using Playnite.SDK.Models;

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

        public ExportBundle BuildBundle(string destination)
        {
            var thumbnailDirectory = Path.Combine(destination, "thumbnails");
            Directory.CreateDirectory(thumbnailDirectory);

            var games = new List<PlayniteExportGame>();
            foreach (var game in api.Database.Games)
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

        public IList<ExportFile> GetImportFiles(ExportBundle bundle)
        {
            var files = new List<ExportFile>
            {
                new ExportFile
                {
                    RepositoryPath = "import/playnite-export.json",
                    LocalPath = bundle.ExportPath
                }
            };

            foreach (var thumbnailPath in Directory.GetFiles(bundle.ThumbnailDirectory))
            {
                files.Add(new ExportFile
                {
                    RepositoryPath = "import/thumbnails/" + Path.GetFileName(thumbnailPath),
                    LocalPath = thumbnailPath
                });
            }

            return files;
        }

        public void CopyExportTo(ExportBundle bundle, string targetPath)
        {
            var targetDirectory = Path.GetDirectoryName(targetPath) ?? ".";
            var targetThumbnailDirectory = Path.Combine(targetDirectory, "thumbnails");

            if (bundle.GameCount > 0)
            {
                Directory.CreateDirectory(targetThumbnailDirectory);
                foreach (var thumbnailPath in Directory.GetFiles(bundle.ThumbnailDirectory))
                {
                    File.Copy(
                        thumbnailPath,
                        Path.Combine(targetThumbnailDirectory, Path.GetFileName(thumbnailPath)),
                        true
                    );
                }
            }

            File.Copy(bundle.ExportPath, targetPath, true);
        }

        private PlayniteExportGame ExportGame(Game game, string thumbnailDirectory)
        {
            var genres = new List<string>();
            if (game.Genres != null)
            {
                foreach (var genre in game.Genres)
                {
                    if (!string.IsNullOrWhiteSpace(genre.Name))
                    {
                        genres.Add(genre.Name);
                    }
                }
            }

            return new PlayniteExportGame
            {
                Name = game.Name,
                Description = game.Description,
                Genres = genres,
                ReleaseDate = FormatReleaseDate(game.ReleaseDate),
                Thumbnail = ExportThumbnail(game, thumbnailDirectory)
            };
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
