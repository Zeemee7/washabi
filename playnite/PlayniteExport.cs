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

    internal sealed class SyncResult
    {
        [SerializationPropertyName("added")]
        public List<string> Added { get; set; }

        [SerializationPropertyName("updated")]
        public List<string> Updated { get; set; }

        [SerializationPropertyName("removed")]
        public List<string> Removed { get; set; }

        [SerializationPropertyName("total")]
        public int Total { get; set; }
    }
}
