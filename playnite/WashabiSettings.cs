using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using Playnite.SDK;
using Playnite.SDK.Data;
using Playnite.SDK.Plugins;

namespace Washabi.Playnite
{
    public sealed class WashabiSettings : ObservableObject, ISettings
    {
        public const string DefaultServerUrl = "https://games.simon-erhardt.de";

        private readonly WashabiPlugin plugin;
        private string serverUrl;
        private string syncToken;
        private string savedServerUrl;
        private string savedSyncToken;

        public WashabiSettings()
        {
        }

        public WashabiSettings(WashabiPlugin plugin)
        {
            this.plugin = plugin;

            var loaded = Load(plugin);
            if (loaded != null)
            {
                serverUrl = loaded.ServerUrl;
                syncToken = loaded.SyncToken;
            }

            serverUrl = NormalizeServerUrl(serverUrl);
            syncToken = NormalizeToken(syncToken);
            SaveSnapshot();
        }

        [SerializationPropertyName("serverUrl")]
        public string ServerUrl
        {
            get { return serverUrl; }
            set { SetValue(ref serverUrl, value); }
        }

        [SerializationPropertyName("syncToken")]
        public string SyncToken
        {
            get { return syncToken; }
            set { SetValue(ref syncToken, value); }
        }

        public string GetServerUrl()
        {
            return NormalizeServerUrl(serverUrl);
        }

        public string GetToken()
        {
            return NormalizeToken(syncToken);
        }

        public void BeginEdit()
        {
            SaveSnapshot();
        }

        public void CancelEdit()
        {
            ServerUrl = savedServerUrl;
            SyncToken = savedSyncToken;
        }

        public void EndEdit()
        {
            ServerUrl = NormalizeServerUrl(serverUrl);
            SyncToken = NormalizeToken(syncToken);
            if (plugin != null)
            {
                plugin.SavePluginSettings(this);
            }
            SaveSnapshot();
        }

        public bool VerifySettings(out List<string> errors)
        {
            errors = new List<string>();
            var url = NormalizeServerUrl(serverUrl);
            Uri endpoint;
            if (string.IsNullOrWhiteSpace(url))
            {
                errors.Add("Server URL is required.");
            }
            else if (!Uri.TryCreate(url, UriKind.Absolute, out endpoint) ||
                (endpoint.Scheme != Uri.UriSchemeHttp &&
                    endpoint.Scheme != Uri.UriSchemeHttps))
            {
                errors.Add("Server URL must be an absolute http or https URL.");
            }

            if (string.IsNullOrWhiteSpace(syncToken))
            {
                errors.Add("Sync token is required.");
            }

            return errors.Count == 0;
        }

        private void SaveSnapshot()
        {
            savedServerUrl = serverUrl;
            savedSyncToken = syncToken;
        }

        private static WashabiSettings Load(WashabiPlugin plugin)
        {
            var saved = plugin.LoadPluginSettings<WashabiSettings>();
            if (saved != null)
            {
                return saved;
            }

            var legacyPath = Path.Combine(
                Path.GetDirectoryName(typeof(WashabiPlugin).Assembly.Location),
                "config.json"
            );
            if (!File.Exists(legacyPath))
            {
                return null;
            }

            try
            {
                var legacy = Serialization.FromJson<WashabiConfig>(
                    File.ReadAllText(legacyPath, Encoding.UTF8)
                );
                if (legacy == null)
                {
                    return null;
                }

                return new WashabiSettings
                {
                    ServerUrl = legacy.GetServerUrl(),
                    SyncToken = legacy.GetToken()
                };
            }
            catch
            {
                return null;
            }
        }

        private static string NormalizeServerUrl(string value)
        {
            return string.IsNullOrWhiteSpace(value)
                ? DefaultServerUrl
                : value.Trim();
        }

        private static string NormalizeToken(string value)
        {
            return value == null ? string.Empty : value.Trim();
        }
    }
}
