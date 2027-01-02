using System;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Media.Animation;
using System.Windows.Shapes;
using System.Windows.Threading;

// Visual overlays for Upgrade (animated edge outline around the active app, inspired
// by Ben 10's Upgrade) and Arise (brief full-screen scan flash when capturing screen
// content into encrypted local knowledge). Pure Theme.cs tokens; click-through and
// topmost so they never block input or steal focus.
partial class Desktop {
    Window upgradeOverlayWin, ariseFlashWin;
    Rectangle upgradeBorderRect;
    DispatcherTimer ariseFlashTimer;

    void Init_UpgradeOverlay(){
        On("upgrade_overlay", delegate(WorkerEvent e){
            bool active = false;
            if(e.Data != null && e.Data.ContainsKey("active") && e.Data["active"] is bool)
                active = (bool)e.Data["active"];
            win.Dispatcher.BeginInvoke(new Action(delegate{
                SetUpgradeOverlay(active);
            }));
        });
        On("arise_saved", delegate(WorkerEvent e){
            win.Dispatcher.BeginInvoke(new Action(delegate{
                FlashAriseOverlay();
            }));
        });
        AppClosing += delegate{
            SetUpgradeOverlay(false);
            if(ariseFlashWin != null){ try{ ariseFlashWin.Close(); }catch{} ariseFlashWin = null; }
        };
    }

    void SetUpgradeOverlay(bool active){
        if(!active){
            if(upgradeOverlayWin != null){
                try{ upgradeOverlayWin.Hide(); }catch{}
            }
            return;
        }
        if(upgradeOverlayWin == null){
            upgradeOverlayWin = new Window{
                WindowStyle = WindowStyle.None,
                AllowsTransparency = true,
                Background = Brushes.Transparent,
                Topmost = true,
                ShowInTaskbar = false,
                ShowActivated = false,
                IsHitTestVisible = false,
                ResizeMode = ResizeMode.NoResize,
                Left = SystemParameters.VirtualScreenLeft,
                Top = SystemParameters.VirtualScreenTop,
                Width = SystemParameters.VirtualScreenWidth,
                Height = SystemParameters.VirtualScreenHeight,
            };
            upgradeBorderRect = new Rectangle{
                StrokeThickness = Theme.S1,
                RadiusX = Theme.RadiusSurface.TopLeft,
                RadiusY = Theme.RadiusSurface.TopLeft,
                StrokeDashArray = new DoubleCollection(new double[]{ 10, 5 }),
                IsHitTestVisible = false,
            };
            upgradeBorderRect.SetResourceReference(Shape.StrokeProperty, Token.Signal);
            upgradeOverlayWin.Content = upgradeBorderRect;
        }
        upgradeOverlayWin.Left = SystemParameters.VirtualScreenLeft;
        upgradeOverlayWin.Top = SystemParameters.VirtualScreenTop;
        upgradeOverlayWin.Width = SystemParameters.VirtualScreenWidth;
        upgradeOverlayWin.Height = SystemParameters.VirtualScreenHeight;
        upgradeOverlayWin.Show();
        if(!testing && SystemParameters.ClientAreaAnimation){
            var anim = new DoubleAnimation(0, 30, TimeSpan.FromSeconds(1.2)){
                RepeatBehavior = RepeatBehavior.Forever,
            };
            upgradeBorderRect.BeginAnimation(Shape.StrokeDashOffsetProperty, anim);
        }
    }

    void FlashAriseOverlay(){
        if(testing) return;
        if(ariseFlashWin == null){
            ariseFlashWin = new Window{
                WindowStyle = WindowStyle.None,
                AllowsTransparency = true,
                Topmost = true,
                ShowInTaskbar = false,
                ShowActivated = false,
                IsHitTestVisible = false,
                ResizeMode = ResizeMode.NoResize,
                Opacity = 0,
            };
            var surface = new Border{ IsHitTestVisible = false };
            surface.SetResourceReference(Border.BorderBrushProperty, Token.Signal);
            surface.BorderThickness = Theme.FocusLine;
            surface.SetResourceReference(Border.BackgroundProperty, Token.Raised);
            ariseFlashWin.Content = surface;
            ariseFlashTimer = new DispatcherTimer{ Interval = TimeSpan.FromMilliseconds(450) };
            ariseFlashTimer.Tick += delegate{
                ariseFlashTimer.Stop();
                if(ariseFlashWin != null) ariseFlashWin.Hide();
            };
        }
        ariseFlashWin.Left = SystemParameters.VirtualScreenLeft;
        ariseFlashWin.Top = SystemParameters.VirtualScreenTop;
        ariseFlashWin.Width = SystemParameters.VirtualScreenWidth;
        ariseFlashWin.Height = SystemParameters.VirtualScreenHeight;
        ariseFlashWin.Show();
        var pulse = new DoubleAnimation(0.28, 0.0, TimeSpan.FromMilliseconds(420));
        ariseFlashWin.BeginAnimation(UIElement.OpacityProperty, pulse);
        ariseFlashTimer.Stop();
        ariseFlashTimer.Start();
    }

    async Task Check_UpgradeOverlay(){
        SetUpgradeOverlay(false);
        await Task.Yield();
    }
}
