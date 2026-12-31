using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Runtime.InteropServices;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Threading;

// Resource monitor, self-healing and automated health checks (resource_guard.py).
// The Settings section can run the checks now; with automatic monitoring on it
// also runs them every two minutes. During a task the worker samples every 25
// seconds and trims memory or clears caches when needed.
partial class Desktop {
    public partial class Profile { public bool AutoMonitor = true; }

    CheckBox resourceMonitorToggle;
    TextBlock resourceStatus, resourceChecks, resourceFacts;
    bool resourceBusy;
    DispatcherTimer resourceTimer;
    string resourceLastProblem = "";

    [StructLayout(LayoutKind.Sequential)]
    struct MemoryStatusEx {
        public uint Length, MemoryLoad;
        public ulong TotalPhys, AvailPhys, TotalPageFile, AvailPageFile, TotalVirtual, AvailVirtual, AvailExtendedVirtual;
    }
    [DllImport("kernel32.dll", SetLastError = true)]
    static extern bool GlobalMemoryStatusEx(ref MemoryStatusEx status);

    static bool MemoryLoad(out int percent, out double freeGb) {
        percent = 0; freeGb = 0;
        if(Environment.OSVersion.Platform != PlatformID.Win32NT) return false;
        var status = new MemoryStatusEx{Length = (uint)Marshal.SizeOf(typeof(MemoryStatusEx))};
        if(!GlobalMemoryStatusEx(ref status)) return false;
        percent = (int)status.MemoryLoad;
        freeGb = status.AvailPhys / 1073741824.0;
        return true;
    }
    double DiskFreePercent() {
        try{
            string root = Path.GetPathRoot(Path.GetFullPath(Root));
            if(String.IsNullOrEmpty(root)) return 100;
            var drive = new DriveInfo(root);
            if(!drive.IsReady || drive.TotalSize <= 0) return 100;
            return drive.AvailableFreeSpace * 100.0 / drive.TotalSize;
        }catch(Exception){return 100;}
    }

    void Init_ResourceGuard() {
        AddSettingsSection("System health", 455, delegate{
            resourceMonitorToggle = Ui.Toggle("Monitor system resources and run health checks automatically");
            resourceFacts = Ui.FactLine();
            resourceStatus = Ui.Note("Not checked yet.");
            resourceChecks = Ui.Note("");
            var run = Ui.Secondary("Run health check", "Run health check", async delegate{ await RunSystemHealth(true); });
            run.HorizontalAlignment = HorizontalAlignment.Left;
            var panel = new StackPanel();
            panel.Children.Add(run);
            panel.Children.Add(resourceFacts);
            panel.Children.Add(resourceStatus);
            panel.Children.Add(resourceChecks);
            return Ui.Rows(
                resourceMonitorToggle,
                Ui.Note("Skyfall trims unused memory, clears caches and checks its integrations without sending anything off this PC."),
                panel);
        },
        delegate(Profile p){
            resourceMonitorToggle.IsChecked = p.AutoMonitor;
            UpdateLocalFacts();
            if(resourceTimer == null || !resourceTimer.IsEnabled) StartResourceTimer();
        },
        delegate(Profile p){
            p.AutoMonitor = resourceMonitorToggle.IsChecked == true;
        },
        null);

        AddSetupCheck("System health", 170, CheckSystemHealthLocal);
        AppClosing += delegate{
            if(resourceTimer != null) resourceTimer.Stop();
        };
    }

    void StartResourceTimer() {
        if(testing || resourceTimer != null) return;
        resourceTimer = new DispatcherTimer{Interval = TimeSpan.FromMinutes(2)};
        resourceTimer.Tick += async delegate{
            if(cfg.AutoMonitor && !Busy) await RunSystemHealth(false);
        };
        resourceTimer.Start();
        win.Dispatcher.BeginInvoke(DispatcherPriority.ApplicationIdle, new Action(async delegate{
            await Task.Delay(4000);
            if(cfg.AutoMonitor && !Busy) await RunSystemHealth(false);
        }));
    }

    void UpdateLocalFacts() {
        if(resourceFacts == null) return;
        int load; double freeGb;
        var facts = new List<string>();
        if(MemoryLoad(out load, out freeGb)) facts.Add("Memory in use " + load + "%");
        facts.Add("Disk free " + DiskFreePercent().ToString("0") + "%");
        resourceFacts.Text = Ui.Facts(facts.ToArray());
    }

    SetupResult CheckSystemHealthLocal() {
        int load; double freeGb;
        if(MemoryLoad(out load, out freeGb) && load >= 90)
            return SetupResult.Problem("Memory use is high (" + load + "%). Close unused apps; Skyfall will release unused memory.");
        double disk = DiskFreePercent();
        if(disk <= 5)
            return SetupResult.Problem("Free disk space is very low (" + disk.ToString("0") + "%). Free some space before large tasks.");
        var facts = new List<string>();
        if(load > 0) facts.Add("memory " + load + "%");
        facts.Add("disk free " + disk.ToString("0") + "%");
        return SetupResult.Ready("Resources look healthy (" + String.Join(", ", facts) + ").");
    }

    void ShowSystemHealth(Dictionary<string, object> answer) {
        if(resourceStatus == null || resourceChecks == null) return;
        object ok, status, level, checksObj;
        answer.TryGetValue("ok", out ok);
        if(!(ok is bool && (bool)ok)) {
            object error; answer.TryGetValue("error", out error);
            resourceStatus.Text = (error as string) ?? "Could not check system health.";
            return;
        }
        answer.TryGetValue("level", out level);
        answer.TryGetValue("status", out status);
        resourceStatus.Text = (status as string) ?? "System resources look normal.";
        var lines = new List<string>();
        if(answer.TryGetValue("checks", out checksObj)) {
            var checks = checksObj as ArrayList;
            if(checks != null) foreach(var row in checks) {
                var item = row as Dictionary<string, object>;
                if(item == null) continue;
                object name, passed, detail;
                item.TryGetValue("name", out name);
                item.TryGetValue("ok", out passed);
                item.TryGetValue("detail", out detail);
                bool good = passed is bool && (bool)passed;
                lines.Add((good ? "OK  " : "Problem  ") + (name as string ?? "Check") + ": " + (detail as string ?? ""));
            }
        }
        resourceChecks.Text = String.Join("\n", lines);
        UpdateLocalFacts();
        string problem = (level as string) == "ok" ? "" : (status as string ?? "");
        if(problem.Length > 0 && problem != resourceLastProblem) {
            resourceLastProblem = problem;
            Add("System", problem);
        } else if(problem.Length == 0) {
            resourceLastProblem = "";
        }
    }

    async Task RunSystemHealth(bool manual) {
        if(resourceBusy) return;
        resourceBusy = true;
        if(manual && resourceStatus != null) resourceStatus.Text = "Checking system health";
        try{
            Dictionary<string, object> answer = await Query("system-health");
            ShowSystemHealth(answer);
        }catch(Exception){
            if(resourceStatus != null) resourceStatus.Text = "Could not check system health.";
        }finally{
            resourceBusy = false;
        }
    }

    async Task Check_ResourceGuard() {
        var fresh = new Profile();
        if(!fresh.AutoMonitor) throw new Exception("Automatic monitoring must default on");
        var copied = json.Deserialize<Profile>(json.Serialize(new Profile{AutoMonitor = false}));
        if(copied.AutoMonitor) throw new Exception("Automatic monitoring setting was not saved");
        if(!json.Deserialize<Profile>("{}").AutoMonitor) throw new Exception("Automatic monitoring must default on for older settings");
        var result = CheckSystemHealthLocal();
        if(result == null || (result.State != "ready" && result.State != "problem"))
            throw new Exception("Local resource check gave no answer");
        if(String.IsNullOrWhiteSpace(result.Text)) throw new Exception("Local resource check gave no text");
        await Task.Yield();
    }
}
