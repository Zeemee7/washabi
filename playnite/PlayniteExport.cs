using System.Collections.Generic;
using Playnite.SDK.Data;
using Playnite.SDK.Models;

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

        [SerializationPropertyName("ReleaseDate")]
        public string ReleaseDate { get; set; }

        [SerializationPropertyName("SourceLibraries")]
        public List<string> SourceLibraries { get; set; }

        [SerializationPropertyName("CriticScore")]
        public int? CriticScore { get; set; }

        [SerializationPropertyName("Added")]
        public string Added { get; set; }

        [SerializationPropertyName("StoreLinks")]
        public List<StoreLinkExport> StoreLinks { get; set; }

        [SerializationPropertyName("CompletionStatus")]
        public string CompletionStatus { get; set; }

        [SerializationPropertyName("Categories")]
        public List<string> Categories { get; set; }

        [SerializationPropertyName("Thumbnail")]
        public string Thumbnail { get; set; }

        [SerializationPropertyName("MetadataHash")]
        public string MetadataHash { get; set; }
    }

    internal sealed class StoreLinkExport
    {
        [SerializationPropertyName("Name")]
        public string Name { get; set; }

        [SerializationPropertyName("Url")]
        public string Url { get; set; }
    }

    internal sealed class PreparedGame
    {
        public Game Game { get; set; }

        public string Title { get; set; }

        public string Description { get; set; }

        public int? Year { get; set; }

        public List<string> SourceLibraries { get; set; }

        public int? CriticScore { get; set; }

        public string Added { get; set; }

        public List<StoreLinkExport> StoreLinks { get; set; }

        public string CompletionStatus { get; set; }

        public List<string> Categories { get; set; }

        public string MetadataHash { get; set; }
    }

    internal sealed class ExportBundle
    {
        public string ExportPath { get; set; }

        public string ThumbnailDirectory { get; set; }

        public int GameCount { get; set; }
    }

    internal sealed class LibrarySnapshot
    {
        [SerializationPropertyName("syncApiVersion")]
        public int SyncApiVersion { get; set; }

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

        [SerializationPropertyName("metadataHash")]
        public string MetadataHash { get; set; }

        [SerializationPropertyName("missingMetadata")]
        public bool MissingMetadata { get; set; }
    }

    internal sealed class AddGamesResult
    {
        [SerializationPropertyName("added")]
        public List<string> Added { get; set; }

        [SerializationPropertyName("updated")]
        public List<string> Updated { get; set; }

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
