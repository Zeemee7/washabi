using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Net;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Playnite.SDK.Data;

namespace Washabi.Playnite
{
    internal sealed class GitHubClient : IDisposable
    {
        private const string ApiBase = "https://api.github.com";
        private const int MaxConcurrentBlobs = 8;

        private readonly HttpClient http;
        private readonly string repository;
        private readonly string branch;

        public GitHubClient(string repository, string branch, string token)
        {
            ServicePointManager.SecurityProtocol |= SecurityProtocolType.Tls12;

            this.repository = repository;
            this.branch = branch;

            http = new HttpClient { Timeout = TimeSpan.FromMinutes(5) };
            http.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", token);
            http.DefaultRequestHeaders.Accept.Add(
                new MediaTypeWithQualityHeaderValue("application/vnd.github+json")
            );
            http.DefaultRequestHeaders.Add("X-GitHub-Api-Version", "2022-11-28");
            http.DefaultRequestHeaders.Add("User-Agent", "washabi-playnite-plugin");
        }

        public async Task SendImportAsync(IList<ExportFile> files)
        {
            var branchRef = "heads/" + branch;
            var reference = await SendAsync<GitHubRef>(
                HttpMethod.Get,
                "/repos/" + repository + "/git/ref/" + branchRef,
                null
            );
            var parentSha = reference.Object.Sha;

            var commit = await SendAsync<GitHubCommit>(
                HttpMethod.Get,
                "/repos/" + repository + "/git/commits/" + parentSha,
                null
            );
            var baseTreeSha = commit.Tree.Sha;

            var entries = await CreateBlobEntriesAsync(files);
            var newTree = await SendAsync<GitHubSha>(
                HttpMethod.Post,
                "/repos/" + repository + "/git/trees",
                new GitHubTreeRequest
                {
                    BaseTree = baseTreeSha,
                    Tree = entries
                }
            );

            var newCommit = await SendAsync<GitHubSha>(
                HttpMethod.Post,
                "/repos/" + repository + "/git/commits",
                new GitHubCommitRequest
                {
                    Message = "chore: Import Playnite library",
                    Tree = newTree.Sha,
                    Parents = new[] { parentSha }
                }
            );

            await SendAsync(
                new HttpMethod("PATCH"),
                "/repos/" + repository + "/git/refs/" + branchRef,
                new GitHubRefUpdate
                {
                    Sha = newCommit.Sha,
                    Force = false
                }
            );
        }

        public void Dispose()
        {
            http.Dispose();
        }

        private async Task<IList<GitHubTreeEntry>> CreateBlobEntriesAsync(IList<ExportFile> files)
        {
            using (var semaphore = new SemaphoreSlim(MaxConcurrentBlobs))
            {
                var tasks = files.Select(async file =>
                {
                    await semaphore.WaitAsync().ConfigureAwait(false);
                    try
                    {
                        var content = Convert.ToBase64String(File.ReadAllBytes(file.LocalPath));
                        var blob = await SendAsync<GitHubSha>(
                            HttpMethod.Post,
                            "/repos/" + repository + "/git/blobs",
                            new GitHubBlobRequest
                            {
                                Content = content,
                                Encoding = "base64"
                            }
                        ).ConfigureAwait(false);

                        return new GitHubTreeEntry
                        {
                            Path = file.RepositoryPath,
                            Mode = "100644",
                            Type = "blob",
                            Sha = blob.Sha
                        };
                    }
                    finally
                    {
                        semaphore.Release();
                    }
                }).ToArray();

                return await Task.WhenAll(tasks).ConfigureAwait(false);
            }
        }

        private async Task<T> SendAsync<T>(HttpMethod method, string path, object body) where T : class
        {
            var content = await SendAsync(method, path, body).ConfigureAwait(false);
            return Serialization.FromJson<T>(content);
        }

        private async Task<string> SendAsync(HttpMethod method, string path, object body)
        {
            using (var request = new HttpRequestMessage(method, ApiBase + path))
            {
                if (body != null)
                {
                    request.Content = new StringContent(
                        Serialization.ToJson(body),
                        Encoding.UTF8,
                        "application/json"
                    );
                }

                using (var response = await http.SendAsync(request).ConfigureAwait(false))
                {
                    var responseBody = await response.Content.ReadAsStringAsync().ConfigureAwait(false);
                    if (!response.IsSuccessStatusCode)
                    {
                        var details = responseBody.Length > 500
                            ? responseBody.Substring(0, 500)
                            : responseBody;
                        throw new InvalidOperationException(
                            "GitHub API " + method + " " + path +
                            " failed with " + (int)response.StatusCode + ": " + details
                        );
                    }
                    return responseBody;
                }
            }
        }
    }

    internal sealed class GitHubRef
    {
        [SerializationPropertyName("object")]
        public GitHubSha Object { get; set; }
    }

    internal sealed class GitHubCommit
    {
        [SerializationPropertyName("tree")]
        public GitHubSha Tree { get; set; }
    }

    internal sealed class GitHubSha
    {
        [SerializationPropertyName("sha")]
        public string Sha { get; set; }
    }

    internal sealed class GitHubBlobRequest
    {
        [SerializationPropertyName("content")]
        public string Content { get; set; }

        [SerializationPropertyName("encoding")]
        public string Encoding { get; set; }
    }

    internal sealed class GitHubTreeEntry
    {
        [SerializationPropertyName("path")]
        public string Path { get; set; }

        [SerializationPropertyName("mode")]
        public string Mode { get; set; }

        [SerializationPropertyName("type")]
        public string Type { get; set; }

        [SerializationPropertyName("sha")]
        public string Sha { get; set; }
    }

    internal sealed class GitHubTreeRequest
    {
        [SerializationPropertyName("base_tree")]
        public string BaseTree { get; set; }

        [SerializationPropertyName("tree")]
        public IList<GitHubTreeEntry> Tree { get; set; }
    }

    internal sealed class GitHubCommitRequest
    {
        [SerializationPropertyName("message")]
        public string Message { get; set; }

        [SerializationPropertyName("tree")]
        public string Tree { get; set; }

        [SerializationPropertyName("parents")]
        public string[] Parents { get; set; }
    }

    internal sealed class GitHubRefUpdate
    {
        [SerializationPropertyName("sha")]
        public string Sha { get; set; }

        [SerializationPropertyName("force")]
        public bool Force { get; set; }
    }
}
