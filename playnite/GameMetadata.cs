using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Net;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;

namespace Washabi.Playnite
{
    internal static class GameMetadata
    {
        private static readonly Regex TagPattern = new Regex(
            "<[^>]+>",
            RegexOptions.Compiled
        );

        private static readonly Regex WhitespacePattern = new Regex(
            @"\s+",
            RegexOptions.Compiled
        );

        public static string PlainText(string value)
        {
            if (value == null)
            {
                return string.Empty;
            }

            var text = TagPattern.Replace(value, " ");
            text = WebUtility.HtmlDecode(text);
            return WhitespacePattern.Replace(text, " ").Trim();
        }

        public static List<string> NormalizeSourceLibraries(
            IEnumerable<string> sourceLibraries
        )
        {
            return NormalizeNames(sourceLibraries);
        }

        public static List<string> NormalizeCategories(
            IEnumerable<string> categories
        )
        {
            return NormalizeNames(categories);
        }

        public static List<StoreLinkExport> NormalizeStoreLinks(
            IEnumerable<StoreLinkExport> storeLinks
        )
        {
            var links = new List<StoreLinkExport>();
            var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            if (storeLinks != null)
            {
                foreach (var value in storeLinks)
                {
                    if (value == null)
                    {
                        continue;
                    }
                    var name = PlainText(value.Name);
                    var url = PlainText(value.Url);
                    if (url.Length == 0)
                    {
                        continue;
                    }
                    var key = name + "\u0000" + url;
                    if (!seen.Add(key))
                    {
                        continue;
                    }
                    links.Add(new StoreLinkExport { Name = name, Url = url });
                }
            }

            links.Sort(
                (left, right) =>
                {
                    var comparison = StringComparer.OrdinalIgnoreCase.Compare(
                        left.Name,
                        right.Name
                    );
                    if (comparison == 0)
                    {
                        comparison = StringComparer.OrdinalIgnoreCase.Compare(
                            left.Url,
                            right.Url
                        );
                    }
                    if (comparison == 0)
                    {
                        comparison = StringComparer.Ordinal.Compare(
                            left.Name,
                            right.Name
                        );
                    }
                    if (comparison == 0)
                    {
                        comparison = StringComparer.Ordinal.Compare(
                            left.Url,
                            right.Url
                        );
                    }
                    return comparison;
                }
            );
            return links;
        }

        private static List<string> NormalizeNames(IEnumerable<string> values)
        {
            var names = new List<string>();
            var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            if (values != null)
            {
                foreach (var value in values)
                {
                    var name = PlainText(value);
                    if (name.Length == 0 || !seen.Add(name))
                    {
                        continue;
                    }
                    names.Add(name);
                }
            }

            names.Sort(
                (left, right) =>
                {
                    var comparison = StringComparer.OrdinalIgnoreCase.Compare(
                        left,
                        right
                    );
                    return comparison != 0
                        ? comparison
                        : StringComparer.Ordinal.Compare(left, right);
                }
            );
            return names;
        }

        public static string ComputeMetadataHash(
            string title,
            string description,
            int? year,
            IEnumerable<string> sourceLibraries,
            string thumbnailFingerprint,
            int? criticScore,
            string added,
            IEnumerable<StoreLinkExport> storeLinks,
            string completionStatus,
            IEnumerable<string> categories
        )
        {
            var normalizedLinks = NormalizeStoreLinks(storeLinks);
            var linkText = new StringBuilder();
            foreach (var link in normalizedLinks)
            {
                if (linkText.Length > 0)
                {
                    linkText.Append('\n');
                }
                linkText.Append(link.Name);
                linkText.Append('\t');
                linkText.Append(link.Url);
            }

            var fields = new[]
            {
                title ?? string.Empty,
                description ?? string.Empty,
                year.HasValue
                    ? year.Value.ToString(CultureInfo.InvariantCulture)
                    : string.Empty,
                string.Join(
                    "\n",
                    NormalizeSourceLibraries(sourceLibraries)
                ),
                string.IsNullOrEmpty(thumbnailFingerprint)
                    ? "missing"
                    : thumbnailFingerprint,
                criticScore.HasValue
                    ? criticScore.Value.ToString(CultureInfo.InvariantCulture)
                    : string.Empty,
                added ?? string.Empty,
                linkText.ToString(),
                completionStatus ?? string.Empty,
                string.Join("\n", NormalizeCategories(categories))
            };

            using (var payload = new MemoryStream())
            {
                AppendUtf8(payload, "washabi-metadata-v2\n");
                foreach (var field in fields)
                {
                    var bytes = Encoding.UTF8.GetBytes(field);
                    AppendUtf8(
                        payload,
                        bytes.Length.ToString(CultureInfo.InvariantCulture) + ":"
                    );
                    payload.Write(bytes, 0, bytes.Length);
                    payload.WriteByte((byte)'\n');
                }

                using (var sha = SHA256.Create())
                {
                    return ToHex(sha.ComputeHash(payload.ToArray()));
                }
            }
        }

        public static string HashFile(string path)
        {
            try
            {
                var info = new FileInfo(path);
                if (!info.Exists)
                {
                    return "missing";
                }
                return "file:"
                    + info.Length.ToString(CultureInfo.InvariantCulture)
                    + ":"
                    + info.LastWriteTimeUtc.Ticks.ToString(CultureInfo.InvariantCulture);
            }
            catch (Exception)
            {
                return "missing";
            }
        }

        private static void AppendUtf8(Stream stream, string value)
        {
            var bytes = Encoding.UTF8.GetBytes(value);
            stream.Write(bytes, 0, bytes.Length);
        }

        private static string ToHex(byte[] bytes)
        {
            return BitConverter.ToString(bytes).Replace("-", string.Empty)
                .ToLowerInvariant();
        }
    }
}
