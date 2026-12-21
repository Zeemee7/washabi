using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Net;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Text;
using System.Threading.Tasks;
using Playnite.SDK.Data;

namespace Washabi.Playnite
{
    internal sealed class WashabiClient : IDisposable
    {
        internal const int SyncApiVersion = 1;
        internal const string SyncApiVersionHeader = "X-Washabi-Sync-Api-Version";

        private readonly HttpClient http;
        private readonly string baseUrl;

        public WashabiClient(string serverUrl, string token)
        {
            ServicePointManager.SecurityProtocol |= SecurityProtocolType.Tls12;

            baseUrl = serverUrl.Trim().TrimEnd('/');
            ValidateServerUrl(baseUrl);
            http = new HttpClient { Timeout = TimeSpan.FromMinutes(10) };
            http.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue(
                "Bearer",
                token
            );
            http.DefaultRequestHeaders.Add("User-Agent", "Washabi-Playnite-Plugin");
            http.DefaultRequestHeaders.Add(
                SyncApiVersionHeader,
                SyncApiVersion.ToString(CultureInfo.InvariantCulture)
            );
        }

        public async Task<LibrarySnapshot> GetLibraryAsync()
        {
            var uri = BuildUri("/api/sync/library");
            using (var response = await http.GetAsync(uri).ConfigureAwait(false))
            {
                var body = await ReadBodyOrThrowAsync(response, uri).ConfigureAwait(false);
                var snapshot = Serialization.FromJson<LibrarySnapshot>(body);
                if (snapshot == null || snapshot.Games == null)
                {
                    return new LibrarySnapshot { Games = new List<LibraryGameIdentity>() };
                }
                return snapshot;
            }
        }

        public async Task<AddGamesResult> SendGamesAsync(string archivePath)
        {
            var uri = BuildUri("/api/sync/games");
            using (var stream = File.OpenRead(archivePath))
            using (var content = new StreamContent(stream))
            using (var request = new HttpRequestMessage(HttpMethod.Post, uri))
            {
                content.Headers.ContentType = new MediaTypeHeaderValue("application/zip");
                request.Content = content;

                using (var response = await http.SendAsync(request).ConfigureAwait(false))
                {
                    var responseBody = await ReadBodyOrThrowAsync(response, uri)
                        .ConfigureAwait(false);
                    return Serialization.FromJson<AddGamesResult>(responseBody);
                }
            }
        }

        public async Task<ReconcileResult> SendReconcileAsync(
            List<ReconcileGame> games
        )
        {
            var uri = BuildUri("/api/sync/reconcile");
            var payload = Serialization.ToJson(new ReconcileRequest { Games = games });
            using (var content = new StringContent(payload, Encoding.UTF8, "application/json"))
            using (var response = await http
                .PostAsync(uri, content)
                .ConfigureAwait(false))
            {
                var responseBody = await ReadBodyOrThrowAsync(response, uri)
                    .ConfigureAwait(false);
                return Serialization.FromJson<ReconcileResult>(responseBody);
            }
        }

        public void Dispose()
        {
            http.Dispose();
        }

        private async Task<string> ReadBodyOrThrowAsync(
            HttpResponseMessage response,
            Uri uri
        )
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
                    "Washabi server request to " + uri +
                    " failed with " + (int)response.StatusCode + ": " + details
                );
            }
            return responseBody;
        }

        private Uri BuildUri(string path)
        {
            Uri endpoint;
            if (!Uri.TryCreate(baseUrl + path, UriKind.Absolute, out endpoint) ||
                (endpoint.Scheme != Uri.UriSchemeHttp &&
                    endpoint.Scheme != Uri.UriSchemeHttps))
            {
                throw new InvalidOperationException(
                    "serverUrl must be an absolute http(s) URL."
                );
            }
            return endpoint;
        }

        private static void ValidateServerUrl(string serverUrl)
        {
            Uri endpoint;
            if (!Uri.TryCreate(serverUrl, UriKind.Absolute, out endpoint) ||
                (endpoint.Scheme != Uri.UriSchemeHttp &&
                    endpoint.Scheme != Uri.UriSchemeHttps))
            {
                throw new InvalidOperationException(
                    "serverUrl must be an absolute http(s) URL."
                );
            }
        }
    }
}
