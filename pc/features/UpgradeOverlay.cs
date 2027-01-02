using System;
using System.Runtime.InteropServices;
using System.Threading;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Media.Animation;
using System.Windows.Shapes;
using System.Windows.Threading;

// Visual overlays for Upgrade (liquid-flow outline expanding from the Skyfall
// dock around the active target app window with a chime sound, inspired by Ben 10's
// Upgrade) and Arise (full-screen particle convergence animation into Skyfall).
partial class Desktop {
    [StructLayout(LayoutKind.Sequential)]
    struct UpgradeRect { public int Left, Top, Right, Bottom; }

    [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr hWnd, out UpgradeRect rect);

    Window upgradeOverlayWin, ariseFlashWin;
    Rectangle upgradeBorderRect;
    Ellipse upgradeOriginRing;
    Canvas upgradeCanvas, ariseCanvas;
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

    static void PlayUpgradeChime(){
        ThreadPool.QueueUserWorkItem(delegate{
            try{
                Console.Beep(880, 90);
                Console.Beep(1320, 140);
            }catch{}
        });
    }

    void PositionUpgradeToTarget(){
        if(upgradeOverlayWin == null || upgradeBorderRect == null) return;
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
        upgradeBorderRect.Width = upgradeOverlayWin.Width;
        upgradeBorderRect.Height = upgradeOverlayWin.Height;
        Canvas.SetLeft(upgradeBorderRect, 0);
        Canvas.SetTop(upgradeBorderRect, 0);
    }

    void SetUpgradeOverlay(bool active){
        bool wasActive = upgradeOverlayActive;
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
            upgradeCanvas = new Canvas{ IsHitTestVisible = false };
            upgradeBorderRect = new Rectangle{
                StrokeThickness = Theme.S1,
                RadiusX = Theme.RadiusSurface.TopLeft,
                RadiusY = Theme.RadiusSurface.TopLeft,
                StrokeDashArray = new DoubleCollection(new double[]{ 12, 5 }),
                IsHitTestVisible = false,
            };
            upgradeBorderRect.SetResourceReference(Shape.StrokeProperty, Token.Signal);
            upgradeOriginRing = new Ellipse{
                Width = Theme.S8,
                Height = Theme.S8,
                StrokeThickness = Theme.S1,
                IsHitTestVisible = false,
                Opacity = 0,
            };
            upgradeOriginRing.SetResourceReference(Shape.StrokeProperty, Token.Signal);
            upgradeCanvas.Children.Add(upgradeOriginRing);
            upgradeCanvas.Children.Add(upgradeBorderRect);
            upgradeOverlayWin.Content = upgradeCanvas;
            upgradeTrackTimer = new DispatcherTimer{ Interval = TimeSpan.FromMilliseconds(100) };
            upgradeTrackTimer.Tick += delegate{
                if(upgradeOverlayActive) PositionUpgradeToTarget();
                else upgradeTrackTimer.Stop();
            };
        }
        PositionUpgradeToTarget();
        upgradeOverlayWin.Show();
        if(!testing){
            if(!wasActive) PlayUpgradeChime();
            upgradeTrackTimer.Start();
            if(SystemParameters.ClientAreaAnimation){
                var march = new DoubleAnimation(0, 34, TimeSpan.FromMilliseconds(950)){
                    RepeatBehavior = RepeatBehavior.Forever,
                };
                upgradeBorderRect.BeginAnimation(Shape.StrokeDashOffsetProperty, march);
                var spread = new DoubleAnimation(0.0, 1.0, TimeSpan.FromMilliseconds(520)){
                    EasingFunction = new SineEase{ EasingMode = EasingMode.EaseOut },
                };
                upgradeBorderRect.BeginAnimation(UIElement.OpacityProperty, spread);
                // Liquid origin pulse from the dock edge
                double ox = upgradeOverlayWin.Width / 2;
                double oy = upgradeOverlayWin.Height - Theme.S6;
                Canvas.SetLeft(upgradeOriginRing, ox - Theme.S4);
                Canvas.SetTop(upgradeOriginRing, oy - Theme.S4);
                var ringGrow = new DoubleAnimation(Theme.S8, upgradeOverlayWin.Width * 1.1, TimeSpan.FromMilliseconds(650)){
                    EasingFunction = new SineEase{ EasingMode = EasingMode.EaseOut },
                };
                var ringFade = new DoubleAnimation(0.85, 0.0, TimeSpan.FromMilliseconds(650));
                upgradeOriginRing.BeginAnimation(FrameworkElement.WidthProperty, ringGrow);
                upgradeOriginRing.BeginAnimation(FrameworkElement.HeightProperty, ringGrow);
                upgradeOriginRing.BeginAnimation(UIElement.OpacityProperty, ringFade);
            }
        }
    }

    void FlashAriseOverlay(){
        if(testing) return;
        double vw = SystemParameters.VirtualScreenWidth;
        double vh = SystemParameters.VirtualScreenHeight;
        if(ariseFlashWin == null){
            ariseCanvas = new Canvas{ IsHitTestVisible = false };
            ariseFlashWin = new Window{
                WindowStyle = WindowStyle.None,
                AllowsTransparency = true,
                Background = Brushes.Transparent,
                Topmost = true,
                ShowInTaskbar = false,
                ShowActivated = false,
                IsHitTestVisible = false,
                ResizeMode = ResizeMode.NoResize,
                Content = ariseCanvas,
            };
            ariseFlashTimer = new DispatcherTimer{ Interval = TimeSpan.FromMilliseconds(850) };
            ariseFlashTimer.Tick += delegate{
                ariseFlashTimer.Stop();
                if(ariseFlashWin != null) ariseFlashWin.Hide();
            };
        }
        ariseFlashWin.Left = SystemParameters.VirtualScreenLeft;
        ariseFlashWin.Top = SystemParameters.VirtualScreenTop;
        ariseFlashWin.Width = vw;
        ariseFlashWin.Height = vh;
        ariseCanvas.Children.Clear();

        // Subtle scan border pulse
        var frame = new Rectangle{
            Width = vw,
            Height = vh,
            StrokeThickness = Theme.S1,
            IsHitTestVisible = false,
            Opacity = 0.55,
        };
        frame.SetResourceReference(Shape.StrokeProperty, Token.Signal);
        ariseCanvas.Children.Add(frame);
        frame.BeginAnimation(UIElement.OpacityProperty, new DoubleAnimation(0.65, 0.0, TimeSpan.FromMilliseconds(750)));

        // Particle convergence animation toward the center-bottom Skyfall anchor
        double tx = vw * 0.5;
        double ty = vh * 0.5;
        var rng = new Random();
        for(int i = 0; i < 28; i++){
            double sx = rng.NextDouble() * vw;
            double sy = rng.NextDouble() * vh;
            var dot = new Ellipse{
                Width = Theme.S2,
                Height = Theme.S2,
                IsHitTestVisible = false,
                Opacity = 0.9,
            };
            dot.SetResourceReference(Shape.FillProperty, Token.Signal);
            Canvas.SetLeft(dot, sx);
            Canvas.SetTop(dot, sy);
            ariseCanvas.Children.Add(dot);

            var ease = new SineEase{ EasingMode = EasingMode.EaseInOut };
            var dur = TimeSpan.FromMilliseconds(560 + rng.Next(220));
            dot.BeginAnimation(Canvas.LeftProperty, new DoubleAnimation(sx, tx, dur){ EasingFunction = ease });
            dot.BeginAnimation(Canvas.TopProperty, new DoubleAnimation(sy, ty, dur){ EasingFunction = ease });
            dot.BeginAnimation(UIElement.OpacityProperty, new DoubleAnimation(0.95, 0.0, dur));
        }

        ariseFlashWin.Show();
        ariseFlashTimer.Stop();
        ariseFlashTimer.Start();
    }

    async Task Check_UpgradeOverlay(){
        SetUpgradeOverlay(false);
        await Task.Yield();
    }
}
