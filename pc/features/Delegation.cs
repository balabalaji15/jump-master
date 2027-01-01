using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Interop;
using System.Windows.Media;
using System.Windows.Media.Animation;
using System.Windows.Shapes;
using System.Windows.Threading;

// OpenCode delegation and the live overlay HUD. Complex software, debugging and research
// sentences from the home screen go to a coding agent CLI on this PC through a worker of its
// own (freefall_pc/features/delegate.py); the rules are in DelegationRules.cs. While an agent
// works, a small always-on-top overlay streams its state and a separate window lists every
// delegated task with its log. Nothing is shared from an app, screen or model key.
partial class Desktop {
    class DelegationTask {
        public string Title="", Agent="Coding agent", Status="DELEGATING", Step="", Hint="", Summary="", Code="";
        public int Retry;
        public DateTime Started=DateTime.Now, Ended;
        public bool Active=true;
        public readonly List<string> Logs=new List<string>();
    }

    // GetWindowLong, SetWindowLong and SetWindowDisplayAffinity are in Native.cs and Companion.cs.
    const int DelegationGwlExStyle=-20, DelegationNoActivate=0x08000000, DelegationToolWindow=0x00000080;

    Window delegateHud, delegateMonitor;
    Border delegateCard, delegateLogBorder;
    StackPanel delegateFull, delegateMonitorList;
    DockPanel delegatePill;
    ScrollViewer delegateLogScroll;
    Ellipse delegateHudDot, delegatePillDot;
    TextBlock delegateAgentText, delegateStatusText, delegateRetryText, delegateStepText, delegateHintText, delegateLogText, delegatePillText, delegateMonitorSaid;
    Button delegateStopButton, delegateLogsButton, delegatePillOpen;
    CheckBox delegateKeep;
    TextBox delegateMonitorLog;
    readonly DispatcherTimer delegateLinger=new DispatcherTimer{Interval=Theme.DelegationLinger};
    readonly List<DelegationTask> delegateTasks=new List<DelegationTask>();
    DelegationTask delegateCurrent, delegateSelected;
    Process delegateWorker;
    bool delegatePillMode, delegateLogShown, delegateStopping, delegateHasEnded, delegateMoved, delegateDragArmed;
    Point delegateDragStart;

    void Init_Delegation(){
        AppClosing+=delegate{DelegationClose();};
        AddTrayItem("Background tasks",delegate{DelegationShowMonitor();});
        delegateLinger.Tick+=delegate{
            delegateLinger.Stop();
            if(delegateHasEnded && delegateKeep!=null && delegateKeep.IsChecked!=true && delegateCard!=null && !delegateCard.IsMouseOver)
                DelegationMinimize();
        };
    }

    // From Run (App.cs): true when the words were taken. Explicit delegation needs no model or key.
    bool TryDelegation(string task){
        if(!DelegationRules.ShouldDelegate(task))return false;
        if(Floating || live || liveOn || liveStarting || mcpTaskId>0 ||
            (handoffRunIdentity!=null && task==(handoffRunTask??"").Trim()))return false;
        if(RoutineRules.Match(task,routineList.Select(r=>SavedOf(r.Name,PlanOf(r))))!=null)return false;
        if(cfg.LocalTasksOnly){
            Add("Issue","Delegated tasks need a coding agent that works on its own. Settings limits desktop tasks to the offline demo and Local commands. Turn that limit off to delegate.");
            return true;
        }
        if(cfg.DraftCheck){
            string held=PrivateWords(1,task);
            if(held!=null){Add("Issue",held);return true;}
        }
        if(delegateWorker!=null || (delegateCurrent!=null && delegateCurrent.Active)){
            Add("Issue","A delegated task is already running. Stop it or wait for it to finish.");
            return true;
        }
        if(closing || sessionLocked)return true;
        string agent=DelegationRules.AgentFromText(task);
        string cwd=DelegationDefaultFolder();
        Prompt.Clear();
        DelegationStart(task,agent,cwd);
        return true;
    }

    static string DelegationDefaultFolder(){
        string docs=Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments);
        if(!String.IsNullOrEmpty(docs) && Directory.Exists(docs))return docs;
        string home=Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
        return !String.IsNullOrEmpty(home) && Directory.Exists(home)?home:"";
    }

    // ---- the worker of this delegation
    // A worker of its own with no model, key, app, screen or identity. The fields a desk adds
    // for a model service are left out, so the request stays the neutral shape delegate.py checks.
    Dictionary<string,object> DelegationRequest(string task,string agent,string cwd) {
        // Fields a desk's request hooks add (exclude_apps, time_limit, base_url, usage_budget,
        // handoff, routines and the rest) are about the desktop or the model, so none is kept.
        var fields=OwnRequest(0,task);
        var keep=new HashSet<string>{"vendor","model","key","task","context","instructions","desktop","mode","app","identity","approved"};
        foreach(var name in fields.Keys.Where(k=>!keep.Contains(k)).ToArray())fields.Remove(name);
        fields["vendor"]=Vendors[0];fields["task"]=task;
        fields["model"]="demo";fields["key"]="";fields["context"]="";fields["instructions"]="";
        fields["desktop"]=true;fields["mode"]="dry-run";fields["app"]="";fields["identity"]="";fields["approved"]=true;
        fields["delegate"]=new Dictionary<string,object>{{"task",task},{"agent",agent},{"cwd",cwd??""}};
        return fields;
    }
    bool DelegationControl(Process w,string op){
        if(w==null)return false;
        try{
            var bytes=Encoding.UTF8.GetBytes(json.Serialize(new Dictionary<string,object>{{"op",op}})+"\n");
            w.StandardInput.BaseStream.Write(bytes,0,bytes.Length);w.StandardInput.BaseStream.Flush();
            return true;
        }catch(IOException){return false;}catch(InvalidOperationException){return false;}
    }
    async Task DelegationWork(Dictionary<string,object> fields,DelegationTask task){
        string request=json.Serialize(fields);
        try{
            using(var w=Process.Start(WorkerStart(false))){
                delegateWorker=w;
                try{
                    var errors=w.StandardError.ReadToEndAsync();
                    var bytes=Encoding.UTF8.GetBytes(request+"\n");
                    w.StandardInput.BaseStream.Write(bytes,0,bytes.Length);w.StandardInput.BaseStream.Flush();
                    string line;
                    while((line=await w.StandardOutput.ReadLineAsync())!=null){
                        Dictionary<string,object> data;
                        try{data=json.Deserialize<Dictionary<string,object>>(line);}catch(ArgumentException){continue;}catch(InvalidOperationException){continue;}
                        if(data!=null && delegateWorker==w)DelegationEvent(task,data);
                    }
                    await errors;w.WaitForExit();
                    if(delegateWorker==w)DelegationEnded(task,delegateStopping,"");
                }catch(Exception e){
                    if(delegateWorker==w)DelegationEnded(task,delegateStopping,e.Message);
                }finally{
                    if(delegateWorker==w)delegateWorker=null;
                }
            }
        }catch(Exception e){
            if(delegateCurrent==task)DelegationEnded(task,delegateStopping,e.Message);
        }
    }

    void DelegationStart(string task,string agent,string cwd){
        DelegationEnsureHud();
        delegateStopping=false;delegateHasEnded=false;delegatePillMode=false;delegateLogShown=false;delegateMoved=false;
        delegateLinger.Stop();
        var t=new DelegationTask{Title=DelegationRules.Shorten(task,90),Agent=DelegationRules.AgentName(agent),Status="DELEGATING",
            Step=DelegationRules.DefaultHint("DELEGATING"),Active=true};
        delegateTasks.Insert(0,t);
        while(delegateTasks.Count>Theme.DelegationHistory){
            var old=delegateTasks[delegateTasks.Count-1];delegateTasks.RemoveAt(delegateTasks.Count-1);
            if(delegateSelected==old)delegateSelected=t;
        }
        delegateCurrent=t;delegateSelected=t;
        DelegationShowMode(false);
        if(!delegateHud.IsVisible)delegateHud.Show();
        delegateHud.UpdateLayout();
        DelegationPlaceHud();
        DelegationFadeIn(delegateFull);
        DelegationRefreshHud();
        DelegationRefreshMonitor();
        if(!testing)Add("Delegated","A coding agent is working on this in the background. Watch the overlay or open Background tasks.");
        var ignored=DelegationWork(DelegationRequest(task,agent,cwd),t);
    }

    void DelegationStop(){
        var w=delegateWorker;
        if(w==null || delegateCurrent==null || !delegateCurrent.Active || delegateStopping)return;
        delegateStopping=true;
        delegateCurrent.Step="Stopping.";delegateCurrent.Hint="Asking the coding agent to stop.";
        DelegationRefreshHud();
        if(!DelegationControl(w,"delegate_stop")){Kill(w);return;}
        var timer=new DispatcherTimer{Interval=TimeSpan.FromMilliseconds(1500)};
        timer.Tick+=delegate{timer.Stop();if(delegateWorker==w)Kill(w);};
        timer.Start();
    }

    void DelegationEnded(DelegationTask task,bool stopped,string problem){
        if(task==null || !task.Active)return;
        string summary=stopped?"Stopped.":(String.IsNullOrWhiteSpace(problem)?"The delegated task ended early.":problem);
        var data=new Dictionary<string,object>{{"kind","delegation_status"},{"status","ERROR"},{"agent",task.Agent},
            {"step",stopped?"Stopped.":"Error."},{"progress_hint",summary},{"summary",summary},{"code",stopped?"cancelled":"worker"}};
        DelegationEvent(task,data);
    }

    // ---- events from the worker
    static string DelegationWord(Dictionary<string,object> data,string key){
        object v;return data.TryGetValue(key,out v)?v as string:null;
    }
    static int DelegationInt(Dictionary<string,object> data,string key){
        object v;return data.TryGetValue(key,out v) && v is int?(int)v:0;
    }
    void DelegationEvent(DelegationTask task,Dictionary<string,object> data){
        if(task==null || data==null)return;
        string kind=DelegationWord(data,"kind");
        if(kind=="delegation_log"){DelegationAppendLog(task,DelegationWord(data,"text")??"");return;}
        if(kind=="error"){
            if(!task.Active)return;
            string why=DelegationWord(data,"text");
            why=String.IsNullOrWhiteSpace(why)?"The delegated task could not start.":why;
            DelegationEvent(task,new Dictionary<string,object>{{"kind","delegation_status"},{"status","ERROR"},{"agent",task.Agent},
                {"step","Error."},{"progress_hint",why},{"summary",why},{"code","worker"}});
            return;
        }
        if(kind!="delegation_status")return;
        string status=DelegationWord(data,"status")??"";
        if(status=="")return;
        string beforeStatus=task.Status, beforeAgent=task.Agent;
        bool wasActive=task.Active;
        string agent=DelegationWord(data,"agent");
        if(!String.IsNullOrEmpty(agent))task.Agent=agent;
        task.Status=status;
        string step=DelegationWord(data,"step"), hint=DelegationWord(data,"progress_hint"), summary=DelegationWord(data,"summary"), code=DelegationWord(data,"code");
        if(!String.IsNullOrEmpty(step))task.Step=step;
        if(!String.IsNullOrEmpty(hint))task.Hint=hint;
        if(!String.IsNullOrEmpty(summary))task.Summary=summary;
        if(!String.IsNullOrEmpty(code))task.Code=code;
        task.Retry=DelegationInt(data,"retry");
        task.Active=DelegationRules.IsActive(status);
        if(!task.Active && task.Ended==default(DateTime))task.Ended=DateTime.Now;
        if(delegateSelected==null)delegateSelected=task;
        if(delegateCurrent==task)DelegationRefreshHud();
        if(status!=beforeStatus || task.Agent!=beforeAgent || !task.Active)DelegationRefreshMonitor();
        if(wasActive && !task.Active){
            delegateStopping=false;
            if(delegateCurrent==task){
                delegateHasEnded=true;
                if(!testing)Add("Delegated",task.Summary!=""?task.Summary:DelegationRules.DefaultHint(status));
                delegateLinger.Stop();
                if(delegateKeep.IsChecked!=true)delegateLinger.Start();
            }
        }
    }
    void DelegationAppendLog(DelegationTask task,string line){
        if(String.IsNullOrEmpty(line))return;
        task.Logs.Add(line);
        if(task.Logs.Count>Theme.DelegationLogKeep)task.Logs.RemoveAt(0);
        var sel=delegateSelected??delegateCurrent;
        if(delegateMonitor!=null && delegateMonitorLog!=null && sel==task){
            if(delegateMonitorLog.Text.Length>0)delegateMonitorLog.AppendText("\r\n");
            delegateMonitorLog.AppendText(line);
            delegateMonitorLog.ScrollToEnd();
        }
        if(delegateCurrent==task && delegateLogShown)DelegationRefreshHudLog();
    }

    // ---- the overlay HUD
    void DelegationEnsureHud(){
        if(delegateHud!=null)return;
        var w=new Window{Title="Delegated task",Width=Theme.DelegationWidth+Theme.ShadowRoom.Left+Theme.ShadowRoom.Right,
            SizeToContent=SizeToContent.Height,WindowStyle=WindowStyle.None,ResizeMode=ResizeMode.NoResize,AllowsTransparency=true,
            Background=null,Topmost=true,ShowInTaskbar=false,ShowActivated=false,UseLayoutRounding=true};
        w.SetResourceReference(Window.FontFamilyProperty,"FontSans");w.FontSize=Theme.SizeBody;
        Ui.Paint(w,Window.ForegroundProperty,Token.Ink);
        w.SourceInitialized+=delegate{
            var h=new WindowInteropHelper(w).Handle;
            SetWindowLong(h,DelegationGwlExStyle,GetWindowLong(h,DelegationGwlExStyle)|DelegationNoActivate|DelegationToolWindow);
            if(!Demo)SetWindowDisplayAffinity(h,0x11);
        };
        w.Closing+=(s,e)=>{if(!closing && delegateHud==w){e.Cancel=true;DelegationMinimize();}};
        delegateCard=new Border{CornerRadius=Theme.RadiusSurface,BorderThickness=Theme.Hairline,Padding=Theme.SurfacePad,Cursor=Cursors.SizeAll,
            Width=Theme.DelegationWidth,HorizontalAlignment=HorizontalAlignment.Center,Opacity=Theme.DelegationOpacity};
        Ui.Paint(delegateCard,Border.BackgroundProperty,Token.Raised);Ui.Paint(delegateCard,Border.BorderBrushProperty,Token.Line);
        delegateCard.Effect=Theme.BarShadow();
        w.Content=new Border{Padding=Theme.ShadowRoom,Child=delegateCard};
        var layers=new Grid();delegateCard.Child=layers;

        delegateFull=new StackPanel();
        var head=new DockPanel();
        delegateHudDot=new Ellipse{Width=Theme.DotSize,Height=Theme.DotSize,Margin=Theme.After,VerticalAlignment=VerticalAlignment.Center};
        Ui.Paint(delegateHudDot,Shape.FillProperty,Token.Signal);
        head.Children.Add(delegateHudDot);
        delegateRetryText=Ui.Text("",Theme.Small,Token.InkSoft);DockPanel.SetDock(delegateRetryText,Dock.Right);head.Children.Add(delegateRetryText);
        var names=new StackPanel{Orientation=Orientation.Horizontal,VerticalAlignment=VerticalAlignment.Center};
        delegateAgentText=Ui.Text("Coding agent",Theme.BodyStrong,Token.Ink);
        delegateStatusText=Ui.Text("DELEGATING",Theme.Small,Token.InkSoft);delegateStatusText.Margin=Theme.Before;
        names.Children.Add(delegateAgentText);names.Children.Add(delegateStatusText);head.Children.Add(names);
        delegateFull.Children.Add(head);
        delegateStepText=Ui.Text("",Theme.Body,Token.Ink);delegateStepText.TextWrapping=TextWrapping.Wrap;delegateStepText.TextTrimming=TextTrimming.None;
        delegateStepText.Margin=Theme.NoteGap;delegateStepText.VerticalAlignment=VerticalAlignment.Top;delegateFull.Children.Add(delegateStepText);
        delegateHintText=Ui.Text("",Theme.Small,Token.InkSoft);delegateHintText.TextWrapping=TextWrapping.Wrap;delegateHintText.TextTrimming=TextTrimming.None;
        delegateHintText.VerticalAlignment=VerticalAlignment.Top;delegateFull.Children.Add(delegateHintText);

        var controls=new WrapPanel{Margin=Theme.Above};
        delegateStopButton=Ui.Secondary("Stop","Stop the delegated task",DelegationStop);delegateStopButton.Margin=Theme.After;controls.Children.Add(delegateStopButton);
        delegateLogsButton=Ui.Plain("Show logs","Show or hide the agent output",DelegationToggleLogs);delegateLogsButton.Margin=Theme.After;controls.Children.Add(delegateLogsButton);
        var monitorButton=Ui.Plain("Tasks","Open the background task monitor",DelegationShowMonitor);monitorButton.Margin=Theme.After;controls.Children.Add(monitorButton);
        delegateKeep=Ui.Toggle("Keep open");delegateKeep.VerticalAlignment=VerticalAlignment.Center;
        delegateKeep.Checked+=delegate{delegateLinger.Stop();};
        delegateKeep.Unchecked+=delegate{if(delegateHasEnded && !delegatePillMode && delegateCard!=null && !delegateCard.IsMouseOver)delegateLinger.Start();};
        controls.Children.Add(delegateKeep);
        delegateFull.Children.Add(controls);

        delegateLogBorder=new Border{BorderThickness=Theme.RuleAbove,Padding=Theme.RowPad,Margin=Theme.Above,Visibility=Visibility.Collapsed};
        Ui.Paint(delegateLogBorder,Border.BorderBrushProperty,Token.Line);
        delegateLogText=Ui.Text("",Theme.Small,Token.InkSoft);delegateLogText.TextWrapping=TextWrapping.Wrap;delegateLogText.TextTrimming=TextTrimming.None;
        delegateLogText.VerticalAlignment=VerticalAlignment.Top;
        delegateLogScroll=new ScrollViewer{Content=delegateLogText,MaxHeight=Theme.DelegationLogHeight,VerticalScrollBarVisibility=ScrollBarVisibility.Auto};
        delegateLogBorder.Child=delegateLogScroll;delegateFull.Children.Add(delegateLogBorder);
        layers.Children.Add(delegateFull);

        delegatePill=new DockPanel{Visibility=Visibility.Collapsed};
        delegatePillDot=new Ellipse{Width=Theme.DotSize,Height=Theme.DotSize,Margin=Theme.After,VerticalAlignment=VerticalAlignment.Center};
        Ui.Paint(delegatePillDot,Shape.FillProperty,Token.Signal);delegatePill.Children.Add(delegatePillDot);
        delegatePillOpen=Ui.Glyph("\uE70D","Show the delegated task",DelegationExpand);
        delegatePillOpen.Width=delegatePillOpen.Height=Theme.PillButton;delegatePillOpen.MinWidth=delegatePillOpen.MinHeight=Theme.PillButton;
        delegatePillOpen.Padding=Theme.NoBorder;delegatePillOpen.Margin=Theme.Before;delegatePillOpen.VerticalAlignment=VerticalAlignment.Center;
        DockPanel.SetDock(delegatePillOpen,Dock.Right);delegatePill.Children.Add(delegatePillOpen);
        delegatePillText=Ui.Text("Coding agent",Theme.Pill,Token.Ink);delegatePillText.Margin=Theme.After;
        delegatePill.Children.Add(delegatePillText);
        layers.Children.Add(delegatePill);

        delegateCard.MouseLeftButtonDown+=(s,e)=>{delegateDragStart=System.Windows.Forms.Cursor.Position.ToPoint();delegateDragArmed=true;};
        delegateCard.MouseMove+=(s,e)=>{
            if(!delegateDragArmed)return;
            if(e.LeftButton!=MouseButtonState.Pressed){delegateDragArmed=false;return;}
            var p=System.Windows.Forms.Cursor.Position.ToPoint();
            if((p-delegateDragStart).Length<6)return;
            delegateDragArmed=false;delegateMoved=true;delegateLinger.Stop();
            delegateHud.DragMove();
        };
        delegateCard.MouseLeftButtonUp+=delegate{delegateDragArmed=false;};
        delegateCard.MouseEnter+=delegate{if(delegateHasEnded && delegateLinger.IsEnabled)delegateLinger.Stop();};
        delegateCard.MouseLeave+=delegate{if(delegateHasEnded && !delegatePillMode && delegateKeep.IsChecked!=true){delegateLinger.Stop();delegateLinger.Start();}};
        delegateHud=w;
    }

    void DelegationShowMode(bool pill){
        delegatePillMode=pill;
        if(delegateFull!=null)delegateFull.Visibility=Show(!pill);
        if(delegatePill!=null)delegatePill.Visibility=Show(pill);
        if(delegateCard!=null){
            delegateCard.CornerRadius=pill?Theme.RadiusPill:Theme.RadiusSurface;
            delegateCard.Padding=pill?Theme.WorkPad:Theme.SurfacePad;
            delegateCard.Width=pill?Double.NaN:Theme.DelegationWidth;
        }
        DelegationRefreshHud();
    }
    void DelegationPlaceHud(){
        if(delegateHud==null || delegateMoved)return;
        var area=SystemParameters.WorkArea;
        double width=delegateHud.ActualWidth>0?delegateHud.ActualWidth:delegateHud.Width;
        if(Double.IsNaN(width) || width<=0)width=Theme.DelegationWidth+Theme.ShadowRoom.Left+Theme.ShadowRoom.Right;
        delegateHud.Left=Math.Max(area.Left,area.Right-width-Theme.DelegationEdge);
        delegateHud.Top=area.Top+Theme.DelegationEdge;
    }
    static void DelegationFadeIn(UIElement el){
        if(!MotionStyle.Allowed || el==null)return;
        var a=new DoubleAnimation(0,1,MotionStyle.Motion){FillBehavior=FillBehavior.Stop};
        el.BeginAnimation(UIElement.OpacityProperty,a);
    }
    void DelegationRefreshHud(){
        if(delegateHud==null || delegateCurrent==null)return;
        var t=delegateCurrent;
        delegateAgentText.Text=t.Agent;
        delegateStatusText.Text=t.Status;
        delegateRetryText.Text=t.Retry>0 && DelegationRules.IsActive(t.Status)?DelegationRules.RetryLabel(t.Retry):"";
        delegateStepText.Text=t.Step!=""?t.Step:DelegationRules.DefaultHint(t.Status);
        delegateHintText.Text=t.Hint;
        delegateHintText.Visibility=Show(!String.IsNullOrEmpty(t.Hint));
        delegateHudDot.Visibility=Show(t.Active);
        if(delegatePillDot!=null)delegatePillDot.Visibility=Show(t.Active);
        delegateStopButton.IsEnabled=t.Active && !delegateStopping;
        string logs=delegateLogShown?"Hide logs":"Show logs";
        delegateLogsButton.Content=logs;
        System.Windows.Automation.AutomationProperties.SetName(delegateLogsButton,logs);
        delegateLogBorder.Visibility=Show(delegateLogShown && !delegatePillMode);
        delegatePillText.Text=DelegationRules.PillText(t.Agent,t.Status);
        if(delegateLogShown)DelegationRefreshHudLog();
    }
    void DelegationRefreshHudLog(){
        if(delegateLogText==null || delegateCurrent==null)return;
        var lines=delegateCurrent.Logs.Skip(Math.Max(0,delegateCurrent.Logs.Count-Theme.DelegationLogLines)).ToArray();
        delegateLogText.Text=String.Join("\r\n",lines);
        if(delegateLogScroll!=null)delegateLogScroll.ScrollToEnd();
    }
    void DelegationToggleLogs(){
        if(delegatePillMode)return;
        delegateLogShown=!delegateLogShown;
        DelegationRefreshHud();
    }
    void DelegationMinimize(){
        delegateLinger.Stop();
        if(delegateHud==null || delegatePillMode)return;
        DelegationShowMode(true);
        delegateHud.UpdateLayout();
        DelegationPlaceHud();
        DelegationFadeIn(delegatePill);
    }
    void DelegationExpand(){
        if(delegateHud==null)return;
        delegateLinger.Stop();
        DelegationShowMode(false);
        delegateHud.UpdateLayout();
        DelegationPlaceHud();
        DelegationFadeIn(delegateFull);
        if(delegateHasEnded && delegateKeep.IsChecked!=true && !delegateCard.IsMouseOver)delegateLinger.Start();
    }

    // ---- the separate background-task monitor
    void DelegationShowMonitor(){
        if(delegateMonitor==null){
            var view=delegateMonitor=new Window{Title="Background tasks",Width=Math.Min(Theme.DelegationMonitorWidth,SystemParameters.WorkArea.Width),
                Height=Math.Min(Theme.DelegationMonitorHeight,SystemParameters.WorkArea.Height),MinWidth=Theme.PracticeWidth,
                WindowStartupLocation=WindowStartupLocation.CenterScreen,UseLayoutRounding=true};
            DeskStyle(view);
            view.SourceInitialized+=delegate{if(!Demo)SetWindowDisplayAffinity(new WindowInteropHelper(view).Handle,0x11);};
            view.Closed+=delegate{if(delegateMonitor==view){delegateMonitor=null;delegateMonitorLog=null;delegateMonitorList=null;delegateMonitorSaid=null;}};
            var pane=new DockPanel{Margin=Theme.WindowPad};
            var head=new StackPanel();DockPanel.SetDock(head,Dock.Top);pane.Children.Add(head);
            head.Children.Add(Ui.Text("Background tasks",Theme.SayLarge,Token.Ink));
            head.Children.Add(Ui.Note("Coding agents running delegated tasks on this PC. Pick a task to read its log."));
            var foot=new StackPanel{Margin=Theme.Above};DockPanel.SetDock(foot,Dock.Bottom);pane.Children.Add(foot);
            delegateMonitorSaid=Ui.Note("No delegated tasks yet.");foot.Children.Add(delegateMonitorSaid);
            var body=new Grid();
            body.RowDefinitions.Add(new RowDefinition{Height=GridLength.Auto});
            body.RowDefinitions.Add(new RowDefinition{Height=new GridLength(1,GridUnitType.Star)});
            delegateMonitorList=new StackPanel();
            body.Children.Add(new ScrollViewer{Content=delegateMonitorList,MaxHeight=Theme.DelegationListHeight,VerticalScrollBarVisibility=ScrollBarVisibility.Auto});
            var logWrap=new Border{BorderThickness=Theme.RuleAbove,Padding=Theme.RowPad};
            Ui.Paint(logWrap,Border.BorderBrushProperty,Token.Line);
            Grid.SetRow(logWrap,1);body.Children.Add(logWrap);
            delegateMonitorLog=new TextBox{IsReadOnly=true,TextWrapping=TextWrapping.Wrap,AcceptsReturn=true,BorderThickness=Theme.NoBorder,
                Padding=Theme.NoBorder,Background=Brushes.Transparent,VerticalScrollBarVisibility=ScrollBarVisibility.Auto};
            Theme.Body.Apply(delegateMonitorLog);
            Ui.Paint(delegateMonitorLog,Control.ForegroundProperty,Token.InkSoft);
            logWrap.Child=delegateMonitorLog;
            pane.Children.Add(body);
            view.Content=pane;
        }
        if(delegateMonitor.WindowState==WindowState.Minimized)delegateMonitor.WindowState=WindowState.Normal;
        delegateMonitor.Show();delegateMonitor.Activate();
        DelegationRefreshMonitor();
    }
    void DelegationRefreshMonitor(){
        if(delegateMonitor==null || delegateMonitorList==null)return;
        delegateMonitorList.Children.Clear();
        foreach(var task in delegateTasks){
            var t=task;
            string label=DelegationRules.PillText(t.Agent,t.Status)+"   \u00B7   "+DelegationRules.Shorten(t.Title,70);
            var b=Ui.Plain(label,"Show the log for "+t.Title,delegate{delegateSelected=t;DelegationRefreshMonitor();});
            b.HorizontalContentAlignment=HorizontalAlignment.Left;
            var row=new Border{Child=b,BorderThickness=Theme.Rule,Padding=Theme.RowPad};
            Ui.Paint(row,Border.BorderBrushProperty,Token.Line);
            delegateMonitorList.Children.Add(row);
        }
        var sel=delegateSelected??delegateCurrent;
        if(delegateMonitorLog!=null)delegateMonitorLog.Text=sel==null?"":String.Join("\r\n",sel.Logs.ToArray());
        if(delegateMonitorLog!=null)delegateMonitorLog.ScrollToEnd();
        if(delegateMonitorSaid!=null)delegateMonitorSaid.Text=sel==null?"No delegated tasks yet.":
            DelegationRules.PillText(sel.Agent,sel.Status)+(sel.Summary!=""?"  \u00B7  "+DelegationRules.Shorten(sel.Summary,160):"");
    }

    void DelegationClose(){
        delegateLinger.Stop();
        delegateStopping=true;
        if(delegateWorker!=null){var w=delegateWorker;delegateWorker=null;Kill(w);}
        if(delegateMonitor!=null){var m=delegateMonitor;delegateMonitor=null;m.Close();}
        if(delegateHud!=null){var h=delegateHud;delegateHud=null;h.Close();}
    }

    // ---- self-test
    static void DelegationExpect(bool ok,string what){if(!ok)throw new Exception("Delegation: "+what);}
    async Task Check_Delegation(){
        bool draft=cfg.DraftCheck, local=cfg.LocalTasksOnly;
        string before=lastError;
        try{
            foreach(var s in new[]{"Build a React dashboard for tracking expenses","Write a Python script that renames files in a folder",
                "Debug this stack trace in my Node app","Fix the failing tests in my project","Refactor the auth module in my repo",
                "Use OpenCode to make a landing page","Ask Aider to add tests for the parser","Delegate this to a coding agent: add dark mode to the settings page",
                "Do deep research on Rust web frameworks and compare them","Research the best open-source CRM tools, compare pricing and features"})
                DelegationExpect(DelegationRules.ShouldDelegate(s),"not delegated: "+s);
            foreach(var s in new[]{"Open Notepad and write a shopping list","Make slides about bees","Create a spreadsheet from this file",
                "Find hotels in Lisbon under $200 a night","Write a short poem about the sea","Rename the scans in my Downloads by what they are",
                "What is the weather in Paris","Make a screenshot of the website","Take a screenshot of the website"})
                DelegationExpect(!DelegationRules.ShouldDelegate(s),"taken as delegated: "+s);
            DelegationExpect(DelegationRules.AgentFromText("Use OpenCode to build it")=="opencode","OpenCode is not named");
            DelegationExpect(DelegationRules.AgentFromText("Ask Aider to fix it")=="aider","Aider is not named");
            DelegationExpect(DelegationRules.AgentFromText("Use Codex for this script")=="codex","Codex is not named");
            DelegationExpect(DelegationRules.RetryLabel(1)=="Retry 1/3" && DelegationRules.RetryLabel(9)=="Retry 3/3","retry text");
            DelegationExpect(DelegationRules.PillText("OpenCode","DONE")=="OpenCode DONE","pill text");

            cfg.DraftCheck=false;cfg.LocalTasksOnly=true;lastError="";
            DelegationExpect(TryDelegation("Build a web app for a bakery"),"local limit did not take the task");
            DelegationExpect(lastError.Contains("offline demo") && delegateWorker==null && delegateHud==null,"local limit started a delegation: "+lastError);
            cfg.LocalTasksOnly=false;cfg.DraftCheck=true;lastError="";
            DelegationExpect(TryDelegation("Build a web app for a bakery, password: tulip-raven"),"password check did not take the task");
            DelegationExpect(lastError.Contains("Possible key or password") && delegateWorker==null && delegateHud==null,"password check started a delegation: "+lastError);
            cfg.DraftCheck=draft;lastError=before;

            DelegationEnsureHud();
            var task=new DelegationTask{Title="Build a bakery website",Agent="Coding agent",Status="DELEGATING",Active=true};
            delegateCurrent=delegateSelected=task;delegateTasks.Insert(0,task);
            delegateStopping=false;delegateHasEnded=false;delegatePillMode=false;delegateLogShown=false;delegateMoved=false;
            if(!delegateHud.IsVisible)delegateHud.Show();
            delegateHud.UpdateLayout();DelegationPlaceHud();DelegationRefreshHud();
            DelegationExpect(delegateHud.IsVisible && delegateFull.Visibility==Visibility.Visible && delegatePill.Visibility!=Visibility.Visible,"HUD is not shown expanded");
            DelegationEvent(task,new Dictionary<string,object>{{"kind","delegation_status"},{"status","THINKING"},{"agent","OpenCode"},{"step","Reading the request"},{"progress_hint","Planning the next step."},{"retry",0},{"timestamp","12:00:01"}});
            DelegationExpect(delegateStatusText.Text=="THINKING" && delegateAgentText.Text=="OpenCode" && delegateStepText.Text=="Reading the request","status is not shown");
            DelegationEvent(task,new Dictionary<string,object>{{"kind","delegation_log"},{"text","editing app.py"},{"status","WORKING"},{"timestamp","12:00:02"}});
            DelegationExpect(task.Logs.Count==1,"the log line was not kept");
            DelegationEvent(task,new Dictionary<string,object>{{"kind","delegation_status"},{"status","VERIFYING"},{"agent","OpenCode"},{"step","Retry 1/3"},{"progress_hint","OpenCode ended with an error. Trying again."},{"retry",1}});
            DelegationExpect(delegateRetryText.Text=="Retry 1/3","the retry count is not shown");
            DelegationToggleLogs();await Settle();
            DelegationExpect(delegateLogShown && delegateLogBorder.Visibility==Visibility.Visible && delegateLogText.Text.Contains("editing app.py"),"logs are not shown");
            DelegationShowMonitor();await Settle();
            DelegationExpect(delegateMonitor!=null && delegateMonitor.IsVisible && delegateMonitorLog.Text.Contains("editing app.py"),"the task monitor is not shown");
            DelegationEvent(task,new Dictionary<string,object>{{"kind","delegation_status"},{"status","DONE"},{"agent","OpenCode"},{"step","Done."},{"progress_hint","Created the bakery website."},{"summary","Created the bakery website."},{"code","done"}});
            await Settle();
            DelegationExpect(delegatePillText.Text=="OpenCode DONE" && !delegateStopButton.IsEnabled,"done is not shown");
            DelegationMinimize();await Settle();
            DelegationExpect(delegatePillMode && delegatePill.Visibility==Visibility.Visible && delegateFull.Visibility!=Visibility.Visible,"HUD did not become the pill");
            DelegationExpand();await Settle();
            DelegationExpect(!delegatePillMode && delegateFull.IsVisible,"HUD did not expand again");
        }finally{
            cfg.DraftCheck=draft;cfg.LocalTasksOnly=local;lastError=before;
            delegateLinger.Stop();
            if(delegateKeep!=null)delegateKeep.IsChecked=false;
            DelegationClose();
            delegateTasks.Clear();delegateCurrent=null;delegateSelected=null;
            delegateHasEnded=false;delegateStopping=false;
        }
        await Settle();
    }
}
