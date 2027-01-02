using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;

// Quick command palette launcher for fast access to Arise, Upgrade, dynamic
// widgets, settings, and saved notes. Pure Theme.cs tokens; C# 5 compatible.
partial class Desktop {
    void Init_QuickPalette(){
        AddTrayItem("Quick palette", delegate{ OpenQuickPalette(); });
    }

    void OpenQuickPalette(){
        var palette = new Window{
            Title = "Skyfall quick palette",
            Width = Theme.CompanionWidth,
            SizeToContent = SizeToContent.Height,
            WindowStartupLocation = WindowStartupLocation.CenterScreen,
            ResizeMode = ResizeMode.NoResize,
            UseLayoutRounding = true,
        };
        Ui.Paint(palette, Window.BackgroundProperty, Token.Ground);
        Ui.Paint(palette, Window.ForegroundProperty, Token.Ink);
        palette.SetResourceReference(Window.FontFamilyProperty, "FontSans");
        palette.FontSize = Theme.SizeBody;

        var actions = new List<Tuple<string, Action>>{
            Tuple.Create("Arise: capture screen notes", (Action)delegate{ Prompt.Text = "Arise"; palette.Close(); Restore(); }),
            Tuple.Create("Upgrade: control active app", (Action)delegate{ Prompt.Text = "Upgrade"; palette.Close(); Restore(); }),
            Tuple.Create("Show live widget", (Action)delegate{ Prompt.Text = "Show widget"; palette.Close(); Restore(); }),
            Tuple.Create("Open arise notes", (Action)delegate{ palette.Close(); OpenAriseViewer(); }),
            Tuple.Create("Open settings", (Action)delegate{ palette.Close(); Restore(); Edit(); }),
        };

        var root = new StackPanel{ Margin = Theme.WindowPad };
        var box = Ui.TextField("Search commands", 120);
        box.Margin = Theme.Below;
        root.Children.Add(box);

        var itemsPanel = new StackPanel();
        root.Children.Add(itemsPanel);

        Action refresh = delegate{
            itemsPanel.Children.Clear();
            string q = (box.Text ?? "").Trim().ToLowerInvariant();
            foreach(var item in actions){
                if(q.Length > 0 && item.Item1.ToLowerInvariant().IndexOf(q, StringComparison.Ordinal) < 0) continue;
                var run = item.Item2;
                var btn = Ui.Secondary(item.Item1, item.Item1, delegate{ run(); });
                btn.HorizontalAlignment = HorizontalAlignment.Stretch;
                btn.HorizontalContentAlignment = HorizontalAlignment.Left;
                btn.Margin = Theme.TranscriptGap;
                itemsPanel.Children.Add(btn);
            }
        };
        box.TextChanged += delegate{ refresh(); };
        palette.PreviewKeyDown += delegate(object s, KeyEventArgs e){
            if(e.Key == Key.Escape) palette.Close();
        };
        refresh();
        palette.Content = root;
        palette.Show();
        box.Focus();
    }

    async Task Check_QuickPalette(){
        await Task.Yield();
    }
}
