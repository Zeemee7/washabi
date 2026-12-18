using Playnite.SDK.Data;

namespace Washabi.Playnite
{
    internal sealed class WashabiConfig
    {
        [SerializationPropertyName("serverUrl")]
        public string ServerUrl { get; set; }

        [SerializationPropertyName("url")]
        public string Url { get; set; }

        [SerializationPropertyName("syncToken")]
        public string SyncToken { get; set; }

        [SerializationPropertyName("token")]
        public string Token { get; set; }

        public string GetServerUrl()
        {
            return !string.IsNullOrWhiteSpace(ServerUrl) ? ServerUrl : Url;
        }

        public string GetToken()
        {
            return !string.IsNullOrWhiteSpace(SyncToken) ? SyncToken : Token;
        }
    }
}
