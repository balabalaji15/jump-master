using System;
using System.Linq;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Automation;
using System.Windows.Controls;

// Startup guide: one next step for a new owner, worked out from the saved
// profile. It is a plain line on the home screen (hidden on the first-key
// screen and while anything runs) and a section in Settings that opens the
// setting it names. It is not a tour and shows nothing over other controls.
partial class Desktop {
    public partial class Profile { public bool GuideHidden; }

    FrameworkElement guideCard;
    TextBlock guideText, guideLine;
    Button guideGo, guideHide, guideOpen;
    CheckBox guideToggle;

    string GuideStep(Profile p,out FrameworkElement target){
        target=null;
        if(!LiveReady){
            target=liveProviderBox;
            return "Next: add a Live voice key in Settings.";
        }
        if(!p.LiveTried)return "Next: start Live and try a spoken request.";
        if(String.IsNullOrEmpty(p.PersonaPreset) && String.IsNullOrEmpty(p.PersonaLength) && String.IsNullOrEmpty(p.PersonaHumor) && String.IsNullOrWhiteSpace(p.PersonaTraits)){
            target=personaPreset;
            return "Next: choose how replies should sound in Settings.";
        }
        if(ChosenSkills(p).Length==0){
            target=skillClarify;
            return "Next: choose talking skills in Settings.";
        }
        return "";
    }

    void Init_OwnerGuide(){
        guideText=Ui.FactLine("");guideText.VerticalAlignment=VerticalAlignment.Center;
        guideGo=Ui.Plain("Open settings","Open the next setting",delegate{OpenGuideStep();});
        guideHide=Ui.Plain("Hide","Hide the startup guide",delegate{cfg.GuideHidden=true;SaveProfile();RefreshGuide();});
        var row=new DockPanel();
        foreach(var b in new[]{guideHide,guideGo}){DockPanel.SetDock(b,Dock.Right);row.Children.Add(b);}
        row.Children.Add(guideText);
        guideCard=Ui.Card(row);guideCard.Visibility=Visibility.Collapsed;
        AddDashboardCard(85,delegate{return guideCard;});

        AddSettingsSection("Startup guide",116,delegate{
            guideLine=Ui.Note("");
            guideOpen=Ui.Secondary("Open the next setting","Open the next setting",delegate{OpenGuideStep();});
            guideOpen.HorizontalAlignment=HorizontalAlignment.Left;
            guideToggle=Ui.Toggle("Show the startup guide on the home screen");
            return Ui.Rows(guideLine,guideOpen,guideToggle);
        },
        delegate(Profile p){
            FrameworkElement target;string line=GuideStep(p,out target);
            guideLine.Text=line==""?"Setup is complete. Change anything here in Settings.":line;
            guideOpen.Visibility=Show(target!=null);
            guideToggle.IsChecked=!p.GuideHidden;
        },
        delegate(Profile p){p.GuideHidden=guideToggle.IsChecked!=true;},
        null);

        SettingsSaved+=RefreshGuide;
        HomeReset+=RefreshGuide;
        TaskStarting+=delegate(RunPlan plan){RefreshGuide();};
        TaskEnded+=delegate(TaskResult result){RefreshGuide();};
        RefreshGuide();
    }

    void OpenGuideStep(){
        FrameworkElement target;GuideStep(cfg,out target);
        if(target==null)return;
        Edit();
        ShowSetting(target);
    }

    void RefreshGuide(){
        if(guideCard==null || Dashboard==null)return;
        FrameworkElement target;string line=GuideStep(cfg,out target);
        bool show=line!="" && !cfg.GuideHidden && !Demo && !Busy && !paused && !liveOn;
        guideText.Text=show?line:"";
        guideGo.Visibility=Show(show && target!=null);
        guideHide.Visibility=Show(show);
        AutomationProperties.SetName(guideCard,show?line:"");
        guideCard.Visibility=Show(show);
        Dashboard.Visibility=Show(Dashboard.Children.OfType<UIElement>().Any(c=>c.Visibility==Visibility.Visible));
    }

    async Task Check_OwnerGuide(){
        int savedVendor=cfg.Vendor;bool savedHidden=cfg.GuideHidden,savedTried=cfg.LiveTried;
        string savedKey=cfg.LiveKey,savedPreset=cfg.PersonaPreset,savedLength=cfg.PersonaLength,savedHumor=cfg.PersonaHumor,savedTraits=cfg.PersonaTraits;
        bool a=cfg.SkillClarify,b=cfg.SkillOutline,c=cfg.SkillCheckBack,d=cfg.SkillRecap,e=cfg.SkillTeach;
        string savedModel=cfg.Models[1];
        try{
            cfg.Vendor=1;if(String.IsNullOrEmpty(cfg.Models[1]))cfg.Models[1]="fixture-model";
            cfg.GuideHidden=false;cfg.LiveKey="";cfg.LiveTried=false;
            cfg.PersonaPreset="";cfg.PersonaLength="";cfg.PersonaHumor="";cfg.PersonaTraits="";
            cfg.SkillClarify=cfg.SkillOutline=cfg.SkillCheckBack=cfg.SkillRecap=cfg.SkillTeach=false;
            Restore();await Settle();RefreshGuide();
            if(!guideCard.IsVisible || guideText.Text!="Next: add a Live voice key in Settings.")
                throw new Exception("The startup guide did not name the Live key step: "+guideText.Text);
            if(!guideGo.IsVisible)throw new Exception("The startup guide did not offer to open the setting");
            cfg.GuideHidden=true;RefreshGuide();
            if(guideCard.IsVisible)throw new Exception("Hiding the startup guide left it on the home screen");
            cfg.GuideHidden=false;cfg.Vendor=0;cfg.LiveKey="own-live-key";
            RefreshGuide();
            if(guideCard.IsVisible)throw new Exception("The startup guide showed on the first-key screen");
        }finally{
            cfg.Vendor=savedVendor;cfg.Models[1]=savedModel;cfg.GuideHidden=savedHidden;cfg.LiveTried=savedTried;cfg.LiveKey=savedKey;
            cfg.PersonaPreset=savedPreset;cfg.PersonaLength=savedLength;cfg.PersonaHumor=savedHumor;cfg.PersonaTraits=savedTraits;
            cfg.SkillClarify=a;cfg.SkillOutline=b;cfg.SkillCheckBack=c;cfg.SkillRecap=d;cfg.SkillTeach=e;
            Restore();Back();RefreshGuide();
        }
    }
}
