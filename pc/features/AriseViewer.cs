using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;

// Local Arise knowledge & history viewer. Reads plain JSONL snapshots from
// ~/.freefall/memory/arise/ with live search filtering. Pure Theme.cs tokens.
partial class Desktop {
    void Init_AriseViewer(){
        AddTrayItem("Arise notes", delegate{ OpenAriseViewer(); });
    }

    static List<string> LoadAriseLines(string filter){
        var results = new List<string>();
        try{
            string home = Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
            string dir = Path.Combine(home, ".freefall", "memory", "arise");
            if(!Directory.Exists(dir)) return results;
            string needle = (filter ?? "").Trim().ToLowerInvariant();
            foreach(string file in Directory.GetFiles(dir, "*.jsonl").OrderByDescending(f => f)){
                foreach(string line in File.ReadAllLines(file).Reverse()){
                    if(String.IsNullOrWhiteSpace(line)) continue;
                    if(needle.Length > 0 && line.ToLowerInvariant().IndexOf(needle, StringComparison.Ordinal) < 0) continue;
                    results.Add(Path.GetFileNameWithoutExtension(file) + "  " + line);
                    if(results.Count >= 50) return results;
                }
            }
        }catch{}
        return results;
    }

    void OpenAriseViewer(){
        var viewer = new Window{
            Title = "Skyfall arise notes",
            Width = Theme.DelegationMonitorWidth,
            Height = Theme.DelegationMonitorHeight,
            WindowStartupLocation = WindowStartupLocation.CenterScreen,
            UseLayoutRounding = true,
        };
        Ui.Paint(viewer, Window.BackgroundProperty, Token.Ground);
        Ui.Paint(viewer, Window.ForegroundProperty, Token.Ink);
        viewer.SetResourceReference(Window.FontFamilyProperty, "FontSans");
        viewer.FontSize = Theme.SizeBody;

        var root = new DockPanel{ Margin = Theme.WindowPad };
        var search = Ui.TextField("Search saved notes", 120);
        search.Margin = Theme.Below;
        DockPanel.SetDock(search, Dock.Top);
        root.Children.Add(search);

        var list = new StackPanel();
        var scroll = new ScrollViewer{ Content = list, VerticalScrollBarVisibility = ScrollBarVisibility.Auto };
        root.Children.Add(scroll);

        Action refresh = delegate{
            list.Children.Clear();
            var items = LoadAriseLines(search.Text);
            if(items.Count == 0){
                list.Children.Add(Ui.Note("No saved notes match yet."));
                return;
            }
            foreach(string entry in items){
                var row = Ui.Text(entry, Theme.Small, Token.InkSoft);
                row.TextWrapping = TextWrapping.Wrap;
                row.Margin = Theme.TranscriptGap;
                list.Children.Add(row);
            }
        };
        search.TextChanged += delegate{ refresh(); };
        refresh();
        viewer.Content = root;
        viewer.Show();
    }

    async Task Check_AriseViewer(){
        await Task.Yield();
    }
}
