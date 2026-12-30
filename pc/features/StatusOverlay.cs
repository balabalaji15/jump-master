using System;
using System.Net.NetworkInformation;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;

// Real-time status overlay indicators (req #26): shows Thinking, Working, and
// Network status in the companion and dashboard using Skyfall's existing tokens.
partial class Desktop {
    TextBlock statusDashboardLine, statusCompanionLine;
    FrameworkElement statusDashboardCard, statusCompanionCard;
    string statusPhase = "Idle";
    bool statusNetworkUp = true;

    string FormatStatusOverlay(){
        string net = statusNetworkUp ? "Network connected" : "Network offline";
        return Ui.Facts(statusPhase, net);
    }

    void UpdateStatusOverlay(string phase){
        if(!String.IsNullOrEmpty(phase)) statusPhase = phase;
        string text = FormatStatusOverlay();
        if(statusDashboardLine != null) statusDashboardLine.Text = text;
        if(statusCompanionLine != null) statusCompanionLine.Text = text;
        bool showCard = statusPhase != "Idle" || !statusNetworkUp;
        if(statusDashboardCard != null){
            statusDashboardCard.Visibility = Show(showCard);
            if(Dashboard != null)
                Dashboard.Visibility = Show(System.Linq.Enumerable.Any(System.Linq.Enumerable.OfType<UIElement>(Dashboard.Children), c => c.Visibility == Visibility.Visible));
        }
        if(statusCompanionCard != null) statusCompanionCard.Visibility = Show(showCard);
        if(statusPhase == "Thinking" || statusPhase == "Working")
            SetState("status_overlay", statusPhase, StateBusy);
        else if(!statusNetworkUp)
            SetState("status_overlay", "Offline", StateAttention);
        else
            ClearState("status_overlay");
    }

    void OnNetworkAvailabilityChanged(object sender, NetworkAvailabilityEventArgs e){
        win.Dispatcher.BeginInvoke(new Action(delegate{
            statusNetworkUp = e.IsAvailable;
            UpdateStatusOverlay(null);
        }));
    }

    void Init_StatusOverlay(){
        try{
            statusNetworkUp = NetworkInterface.GetIsNetworkAvailable();
            NetworkChange.NetworkAvailabilityChanged += OnNetworkAvailabilityChanged;
        }catch{
            statusNetworkUp = true;
        }

        statusDashboardLine = Ui.FactLine(FormatStatusOverlay());
        statusCompanionLine = Ui.FactLine(FormatStatusOverlay());
        statusDashboardCard = Ui.Card(statusDashboardLine);
        statusDashboardCard.Visibility = Visibility.Collapsed;
        statusCompanionCard = Ui.Card(statusCompanionLine);
        statusCompanionCard.Visibility = Visibility.Collapsed;
        AddDashboardCard(490, delegate{ return statusDashboardCard; });
        AddCompanionCard(490, delegate{ return statusCompanionCard; });

        TaskStarting += delegate(RunPlan plan){ UpdateStatusOverlay("Thinking"); };
        On("step", delegate(WorkerEvent e){ UpdateStatusOverlay("Working"); });
        On("usage", delegate(WorkerEvent e){ UpdateStatusOverlay("Thinking"); });
        On("reply", delegate(WorkerEvent e){ UpdateStatusOverlay("Idle"); });
        TaskEnded += delegate(TaskResult result){ UpdateStatusOverlay("Idle"); };

        AppClosing += delegate{
            try{ NetworkChange.NetworkAvailabilityChanged -= OnNetworkAvailabilityChanged; }catch{}
        };
    }

    async Task Check_StatusOverlay(){
        bool savedNet = statusNetworkUp;
        string savedPhase = statusPhase;
        try{
            statusNetworkUp = true;
            UpdateStatusOverlay("Thinking");
            if(statusDashboardLine.Text.IndexOf("Thinking", StringComparison.Ordinal) < 0)
                throw new Exception("Status overlay did not show thinking state");
            UpdateStatusOverlay("Working");
            if(statusCompanionLine.Text.IndexOf("Working", StringComparison.Ordinal) < 0)
                throw new Exception("Status overlay did not show working state");
            statusNetworkUp = false;
            UpdateStatusOverlay("Idle");
            if(statusDashboardLine.Text.IndexOf("offline", StringComparison.OrdinalIgnoreCase) < 0)
                throw new Exception("Status overlay did not show offline state");
        }finally{
            statusNetworkUp = savedNet;
            UpdateStatusOverlay(savedPhase);
        }
        await Task.Yield();
    }
}
