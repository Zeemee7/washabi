using Playnite.SDK.Data;

namespace Washabi.Playnite
{
    internal sealed class WashabiConfig
    {
        [SerializationPropertyName("githubToken")]
        public string GitHubToken { get; set; }

        [SerializationPropertyName("token")]
        public string Token { get; set; }

        [SerializationPropertyName("repository")]
        public string Repository { get; set; }

        [SerializationPropertyName("branch")]
        public string Branch { get; set; }

        public string GetToken()
        {
            return !string.IsNullOrWhiteSpace(GitHubToken) ? GitHubToken : Token;
        }
    }
}
