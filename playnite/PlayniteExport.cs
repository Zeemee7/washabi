using System.Collections.Generic;
using Playnite.SDK.Data;

namespace Washabi.Playnite
{
    internal sealed class PlayniteExport
    {
        [SerializationPropertyName("games")]
        public List<PlayniteExportGame> Games { get; set; }
    }

    internal sealed class PlayniteExportGame
    {
        [SerializationPropertyName("Id")]
        public string Id { get; set; }

        [SerializationPropertyName("Name")]
        public string Name { get; set; }

        [SerializationPropertyName("Description")]
        public string Description { get; set; }

        [SerializationPropertyName("Genres")]
        public List<string> Genres { get; set; }

        [SerializationPropertyName("ReleaseDate")]
        public string ReleaseDate { get; set; }

        [SerializationPropertyName("Thumbnail")]
        public string Thumbnail { get; set; }
    }

    internal sealed class ExportBundle
    {
        public string ExportPath { get; set; }

        public string ThumbnailDirectory { get; set; }

        public int GameCount { get; set; }
    }

    internal sealed class LibrarySnapshot
    {
        [SerializationPropertyName("games")]
        public List<LibraryGameIdentity> Games { get; set; }
    }

    internal sealed class LibraryGameIdentity
    {
        [SerializationPropertyName("id")]
        public string Id { get; set; }

        [SerializationPropertyName("title")]
        public string Title { get; set; }

        [SerializationPropertyName("playniteId")]
        public string PlayniteId { get; set; }
    }

    internal sealed class AddGamesResult
    {
        [SerializationPropertyName("added")]
        public List<string> Added { get; set; }

        [SerializationPropertyName("skipped")]
        public List<string> Skipped { get; set; }

        [SerializationPropertyName("total")]
        public int Total { get; set; }
    }

    internal sealed class ReconcileRequest
    {
        [SerializationPropertyName("games")]
        public List<ReconcileGame> Games { get; set; }
    }

    internal sealed class ReconcileGame
    {
        [SerializationPropertyName("Id")]
        public string Id { get; set; }

        [SerializationPropertyName("Name")]
        public string Name { get; set; }
    }

    internal sealed class ReconcileResult
    {
        [SerializationPropertyName("removed")]
        public List<string> Removed { get; set; }

        [SerializationPropertyName("total")]
        public int Total { get; set; }
    }
}
