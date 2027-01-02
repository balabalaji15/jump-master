using System;
using System.Runtime.InteropServices;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Media.Animation;
using System.Windows.Shapes;
using System.Windows.Threading;

// Visual overlays for Upgrade (animated edge outline that tracks the active
// target app window, inspired by Ben 10's Upgrade) and Arise (brief full-screen
// scan flash when capturing screen content into plain local knowledge).
partial class Desktop {
    [StructLayout(LayoutKind.Sequential)]
    struct UpgradeRect { public int Left, Top, Right, Bottom; }

    [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr hWnd, out UpgradeRect rect);

    Window upgradeOverlayWin, ariseFlashWin;
    Rectangle upgradeBorderRect;
    DispatcherTimer ariseFlashTimer, upgradeTrackTimer;
    bool upgradeOverlayActive;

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

    void PositionUpgradeToTarget(){
        if(upgradeOverlayWin == null) return;
        IntPtr hwnd = IntPtr.Zero;
        try{ hwnd = GetForegroundWindow(); }catch{}
        UpgradeRect r;
        if(hwnd != IntPtr.Zero && GetWindowRect(hwnd, out r) && (r.Right - r.Left) > 80 && (r.Bottom - r.Top) > 80){
            upgradeOverlayWin.Left = r.Left;
            upgradeOverlayWin.Top = r.Top;
            upgradeOverlayWin.Width = r.Right - r.Left;
            upgradeOverlayWin.Height = r.Bottom - r.Top;
        }else{
            upgradeOverlayWin.Left = SystemParameters.VirtualScreenLeft;
            upgradeOverlayWin.Top = SystemParameters.VirtualScreenTop;
            upgradeOverlayWin.Width = SystemParameters.VirtualScreenWidth;
            upgradeOverlayWin.Height = SystemParameters.VirtualScreenHeight;
        }
    }

    void SetUpgradeOverlay(bool active){
        upgradeOverlayActive = active;
        if(!active){
            if(upgradeTrackTimer != null) upgradeTrackTimer.Stop();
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
            upgradeTrackTimer = new DispatcherTimer{ Interval = TimeSpan.FromMilliseconds(100) };
            upgradeTrackTimer.Tick += delegate{
                if(upgradeOverlayActive) PositionUpgradeToTarget();
                else upgradeTrackTimer.Stop();
            };
        }
        PositionUpgradeToTarget();
        upgradeOverlayWin.Show();
        if(!testing){
            upgradeTrackTimer.Start();
            if(SystemParameters.ClientAreaAnimation){
                var anim = new DoubleAnimation(0, 30, TimeSpan.FromSeconds(1.2)){
                    RepeatBehavior = RepeatBehavior.Forever,
                };
                upgradeBorderRect.BeginAnimation(Shape.StrokeDashOffsetProperty, anim);
            }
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
