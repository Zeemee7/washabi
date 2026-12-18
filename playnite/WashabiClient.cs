using System;
using System.IO;
using System.Net;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Threading.Tasks;
using Playnite.SDK.Data;

namespace Washabi.Playnite
{
    internal sealed class WashabiClient : IDisposable
    {
        private readonly HttpClient http;
        private readonly Uri syncUri;

        public WashabiClient(string serverUrl, string token)
        {
            ServicePointManager.SecurityProtocol |= SecurityProtocolType.Tls12;

            syncUri = BuildSyncUri(serverUrl);
            http = new HttpClient { Timeout = TimeSpan.FromMinutes(10) };
            http.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue(
                "Bearer",
                token
            );
            http.DefaultRequestHeaders.Add("User-Agent", "washabi-playnite-plugin");
        }

        public async Task<SyncResult> SendArchiveAsync(string archivePath)
        {
            using (var stream = File.OpenRead(archivePath))
            using (var content = new StreamContent(stream))
            using (var request = new HttpRequestMessage(HttpMethod.Post, syncUri))
            {
                content.Headers.ContentType = new MediaTypeHeaderValue("application/zip");
                request.Content = content;

                using (var response = await http.SendAsync(request).ConfigureAwait(false))
                {
                    var responseBody = await response.Content
                        .ReadAsStringAsync()
                        .ConfigureAwait(false);
                    if (!response.IsSuccessStatusCode)
                    {
                        var details = responseBody.Length > 500
                            ? responseBody.Substring(0, 500)
                            : responseBody;
                        throw new InvalidOperationException(
                            "washabi server POST " + syncUri +
                            " failed with " + (int)response.StatusCode + ": " + details
                        );
                    }

                    return Serialization.FromJson<SyncResult>(responseBody);
                }
            }
        }

        public void Dispose()
        {
            http.Dispose();
        }

        private static Uri BuildSyncUri(string serverUrl)
        {
            var trimmed = serverUrl.Trim().TrimEnd('/');
            Uri endpoint;
            if (!Uri.TryCreate(trimmed + "/api/sync", UriKind.Absolute, out endpoint) ||
                (endpoint.Scheme != Uri.UriSchemeHttp &&
                    endpoint.Scheme != Uri.UriSchemeHttps))
            {
                throw new InvalidOperationException(
                    "serverUrl must be an absolute http(s) URL."
                );
            }
            return endpoint;
        }
    }
}
