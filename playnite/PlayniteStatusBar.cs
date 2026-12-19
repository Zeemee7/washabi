using System;
using System.Reflection;
using System.Windows;
using Playnite.SDK;

namespace Washabi.Playnite
{
    internal sealed class PlayniteStatusBar
    {
        private readonly IPlayniteAPI api;
        private readonly ILogger logger;
        private bool warned;

        public PlayniteStatusBar(IPlayniteAPI api, ILogger logger)
        {
            this.api = api;
            this.logger = logger;
        }

        public void ShowProgress(int synced, int total)
        {
            var text = string.Format(
                "Synced {0}/{1} games to Washabi",
                synced,
                total
            );
            RunOnUiThread(() =>
            {
                var model = FindMainViewModel();
                if (model == null)
                {
                    WarnOnce(
                        null,
                        "Could not find Playnite's status bar to show sync progress."
                    );
                    return;
                }

                SetProperty(model, "ProgressTotal", (double)total);
                SetProperty(model, "ProgressValue", (double)synced);
                SetProperty(model, "ProgressStatus", text);
                SetProperty(model, "ProgressActive", true);
            });
        }

        public void Hide()
        {
            RunOnUiThread(() =>
            {
                var model = FindMainViewModel();
                if (model != null)
                {
                    SetProperty(model, "ProgressActive", false);
                }
            });
        }

        private void RunOnUiThread(Action action)
        {
            try
            {
                var dispatcher = api.MainView.UIDispatcher;
                if (dispatcher == null || dispatcher.CheckAccess())
                {
                    action();
                }
                else
                {
                    dispatcher.BeginInvoke(new Action(action));
                }
            }
            catch (Exception ex)
            {
                WarnOnce(ex, "Could not update Playnite's status bar progress.");
            }
        }

        private static object FindMainViewModel()
        {
            var app = Application.Current;
            if (app == null)
            {
                return null;
            }

            if (app.MainWindow != null && HasProgress(app.MainWindow.DataContext))
            {
                return app.MainWindow.DataContext;
            }

            foreach (Window window in app.Windows)
            {
                if (HasProgress(window.DataContext))
                {
                    return window.DataContext;
                }
            }

            return null;
        }

        private static bool HasProgress(object model)
        {
            if (model == null)
            {
                return false;
            }
            return GetProperty(model, "ProgressStatus") != null
                && GetProperty(model, "ProgressActive") != null;
        }

        private static void SetProperty(object model, string name, object value)
        {
            var property = GetProperty(model, name);
            if (property != null && property.CanWrite)
            {
                property.SetValue(model, value, null);
            }
        }

        private static PropertyInfo GetProperty(object model, string name)
        {
            return model.GetType().GetProperty(
                name,
                BindingFlags.Public | BindingFlags.Instance
            );
        }

        private void WarnOnce(Exception exception, string message)
        {
            if (warned)
            {
                return;
            }
            warned = true;
            if (exception != null)
            {
                logger.Warn(exception, message);
            }
            else
            {
                logger.Warn(message);
            }
        }
    }
}
