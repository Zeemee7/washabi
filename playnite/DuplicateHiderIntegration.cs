using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using Playnite.SDK;
using Playnite.SDK.Models;

namespace Washabi.Playnite
{
    internal static class DuplicateHiderIntegration
    {
        private static readonly Guid DuplicateHiderId = Guid.Parse(
            "382f8003-8ed0-4e47-ae93-05b43c9c6c32"
        );

        public static Dictionary<Guid, List<Game>> GetCopyGroups(
            IPlayniteAPI api,
            ILogger logger
        )
        {
            try
            {
                var plugin = api.Addons.Plugins.FirstOrDefault(
                    candidate => candidate.Id == DuplicateHiderId
                );
                if (plugin == null)
                {
                    logger.Warn(
                        "DuplicateHider is not installed; duplicate source libraries cannot be merged."
                    );
                    return null;
                }

                object instance = plugin;
                var pluginType = plugin.GetType();
                var instanceProperty = pluginType.GetProperty(
                    "Instance",
                    BindingFlags.Public | BindingFlags.Static
                );
                if (instanceProperty != null)
                {
                    instance = instanceProperty.GetValue(null, null) ?? plugin;
                }

                var type = instance.GetType();
                var groupsProperty = type.GetProperty(
                    "GuidToCopies",
                    BindingFlags.Public
                        | BindingFlags.NonPublic
                        | BindingFlags.Instance
                );
                if (groupsProperty != null)
                {
                    var direct =
                        groupsProperty.GetValue(instance, null)
                        as Dictionary<Guid, List<Game>>;
                    if (direct != null)
                    {
                        return CopyGroups(direct);
                    }
                }

                var indexProperty = type.GetProperty(
                    "Index",
                    BindingFlags.Public
                        | BindingFlags.NonPublic
                        | BindingFlags.Instance
                );
                if (indexProperty != null)
                {
                    var index =
                        indexProperty.GetValue(instance, null)
                        as Dictionary<string, List<Guid>>;
                    if (index != null)
                    {
                        var fromIndex = new Dictionary<Guid, List<Game>>();
                        foreach (var ids in index.Values)
                        {
                            if (ids == null)
                            {
                                continue;
                            }
                            var copies = ids
                                .Select(id => api.Database.Games.Get(id))
                                .Where(game => game != null)
                                .ToList();
                            foreach (var copy in copies)
                            {
                                fromIndex[copy.Id] = copies;
                            }
                        }
                        return fromIndex;
                    }
                }

                logger.Warn(
                    "Could not read DuplicateHider duplicate groups; hidden games are excluded without source merging."
                );
            }
            catch (Exception ex)
            {
                logger.Warn(
                    ex,
                    "Could not read DuplicateHider duplicate groups; hidden games are excluded without source merging."
                );
            }

            return null;
        }

        private static Dictionary<Guid, List<Game>> CopyGroups(
            Dictionary<Guid, List<Game>> source
        )
        {
            var groups = new Dictionary<Guid, List<Game>>();
            foreach (var pair in source)
            {
                if (pair.Value == null)
                {
                    continue;
                }
                var copies = pair.Value
                    .Where(game => game != null)
                    .ToList();
                foreach (var copy in copies)
                {
                    groups[copy.Id] = copies;
                }
            }
            return groups;
        }
    }
}
