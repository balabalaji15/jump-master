using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;

// Live floating dynamic widget overlay (req #8). Listens for "widget_show"
// events from dynamic_widgets.py and presents a clean, dismissible card in
// front of the screen using Skyfall's Theme.cs tokens.
partial class Desktop {
    Window dynamicWidgetWin;

    void Init_DynamicWidgetOverlay(){
        On("widget_show", delegate(WorkerEvent e){
            if(e.Data == null || !e.Data.ContainsKey("widget")) return;
            var spec = e.Data["widget"] as Dictionary<string,object>;
            if(spec == null) return;
            win.Dispatcher.BeginInvoke(new Action(delegate{
                ShowDynamicWidget(spec);
            }));
        });
        AppClosing += delegate{
            if(dynamicWidgetWin != null){ try{ dynamicWidgetWin.Close(); }catch{} dynamicWidgetWin = null; }
        };
    }

    void ShowDynamicWidget(Dictionary<string,object> spec){
        if(testing) return;
        string title = spec.ContainsKey("title") ? Convert.ToString(spec["title"]) : "Widget";
        string kind = spec.ContainsKey("kind") ? Convert.ToString(spec["kind"]) : "metric";
        string bodyText = "";
        if(spec.ContainsKey("data") && spec["data"] is Dictionary<string,object>){
            var data = (Dictionary<string,object>)spec["data"];
            var lines = new List<string>();
            foreach(var kv in data) lines.Add(kv.Key + ": " + Convert.ToString(kv.Value));
            bodyText = String.Join("\n", lines.ToArray());
        }

        if(dynamicWidgetWin != null){ try{ dynamicWidgetWin.Close(); }catch{} }
        var card = new Border{
            CornerRadius = Theme.RadiusSurface,
            BorderThickness = Theme.Hairline,
            Padding = Theme.SurfacePad,
            Effect = Theme.BarShadow(),
        };
        card.SetResourceReference(Border.BackgroundProperty, Token.Raised);
        card.SetResourceReference(Border.BorderBrushProperty, Token.Edge);

        var stack = new StackPanel();
        var head = new DockPanel();
        var closeBtn = Ui.Plain("Close", "Close widget", delegate{
            if(dynamicWidgetWin != null){ try{ dynamicWidgetWin.Close(); }catch{} dynamicWidgetWin = null; }
        });
        DockPanel.SetDock(closeBtn, Dock.Right);
        head.Children.Add(closeBtn);
        head.Children.Add(Ui.Text(title, Theme.BodyStrong, Token.Ink));
        stack.Children.Add(head);
        stack.Children.Add(Ui.FactLine(kind));
        if(bodyText.Length > 0){
            var body = Ui.Text(bodyText, Theme.Body, Token.InkSoft);
            body.Margin = Theme.NoteGap;
            body.TextWrapping = TextWrapping.Wrap;
            stack.Children.Add(body);
        }
        card.Child = stack;

        dynamicWidgetWin = new Window{
            WindowStyle = WindowStyle.None,
            AllowsTransparency = true,
            Background = System.Windows.Media.Brushes.Transparent,
            Topmost = true,
            ShowInTaskbar = false,
            Width = Theme.CardWidth,
            SizeToContent = SizeToContent.Height,
            Left = SystemParameters.WorkArea.Right - Theme.CardWidth - Theme.S6,
            Top = SystemParameters.WorkArea.Top + Theme.S6,
            Content = card,
        };
        dynamicWidgetWin.Show();
    }

    async Task Check_DynamicWidgetOverlay(){
        await Task.Yield();
    }
}
