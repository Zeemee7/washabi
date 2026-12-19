using System.ComponentModel;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Data;

namespace Washabi.Playnite
{
    public sealed class WashabiSettingsView : UserControl
    {
        public WashabiSettingsView()
        {
            var panel = new StackPanel
            {
                Margin = new Thickness(20)
            };

            panel.Children.Add(new TextBlock
            {
                Text = "Washabi Sync",
                FontSize = 18,
                FontWeight = FontWeights.SemiBold,
                Margin = new Thickness(0, 0, 0, 12)
            });

            panel.Children.Add(new TextBlock
            {
                Text = "Server URL"
            });

            var serverUrlBox = new TextBox
            {
                Margin = new Thickness(0, 4, 0, 12)
            };
            serverUrlBox.SetBinding(
                TextBox.TextProperty,
                new Binding(nameof(WashabiSettings.ServerUrl))
                {
                    UpdateSourceTrigger = UpdateSourceTrigger.PropertyChanged
                }
            );
            panel.Children.Add(serverUrlBox);

            panel.Children.Add(new TextBlock
            {
                Text = "Sync token"
            });

            var tokenBox = new PasswordBox
            {
                Margin = new Thickness(0, 4, 0, 4)
            };
            tokenBox.PasswordChanged += (sender, args) =>
            {
                var settings = DataContext as WashabiSettings;
                var password = tokenBox.Password ?? string.Empty;
                if (settings != null && password != settings.GetToken())
                {
                    settings.SyncToken = password;
                }
            };
            panel.Children.Add(tokenBox);

            panel.Children.Add(new TextBlock
            {
                Text = "Use the same token as the server's WASHABI_SYNC_TOKEN.",
                TextWrapping = TextWrapping.Wrap,
                Opacity = 0.7
            });

            DataContextChanged += (sender, args) =>
            {
                var notify = DataContext as INotifyPropertyChanged;
                if (notify != null)
                {
                    notify.PropertyChanged += (s, e) => SyncTokenBox(
                        tokenBox,
                        DataContext as WashabiSettings
                    );
                }
                SyncTokenBox(tokenBox, DataContext as WashabiSettings);
            };

            Content = panel;
        }

        private static void SyncTokenBox(PasswordBox tokenBox, WashabiSettings settings)
        {
            var value = settings == null ? string.Empty : settings.GetToken();
            if (tokenBox.Password != value)
            {
                tokenBox.Password = value;
            }
        }
    }
}
