using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using System.Windows.Controls;

// Primary user profile persistence (req #11): identifies the primary user locally
// and shares optional name, role and preferences with model tasks.
partial class Desktop {
    public partial class Profile {
        public string UserName = "";
        public string UserRole = "";
        public string UserPreferences = "";
    }

    TextBox userNameBox, userRoleBox, userPrefsBox;

    void Init_UserProfile(){
        AddSettingsSection("Your profile", 314, delegate{
            userNameBox = Ui.TextField("Your name", 60);
            userRoleBox = Ui.TextField("Your role", 80);
            userPrefsBox = Ui.TextField("Working preferences", 240);
            return Ui.Rows(
                Ui.Field("Your name", userNameBox),
                Ui.Field("Your role", userRoleBox),
                Ui.Field("Working preferences", userPrefsBox,
                    Ui.Note("Saved on this PC and sent to the model with each task.")));
        },
        delegate(Profile p){
            userNameBox.Text = p.UserName ?? "";
            userRoleBox.Text = p.UserRole ?? "";
            userPrefsBox.Text = p.UserPreferences ?? "";
        },
        delegate(Profile p){
            p.UserName = (userNameBox.Text ?? "").Trim();
            p.UserRole = (userRoleBox.Text ?? "").Trim();
            p.UserPreferences = (userPrefsBox.Text ?? "").Trim();
        },
        delegate{
            if((userNameBox.Text ?? "").Trim().Length > 60) return "Keep your name under 60 characters.";
            if((userRoleBox.Text ?? "").Trim().Length > 80) return "Keep your role under 80 characters.";
            if((userPrefsBox.Text ?? "").Trim().Length > 240) return "Keep your preferences under 240 characters.";
            return null;
        });

        AddRequestFields(delegate(RunPlan plan, Dictionary<string,object> request){
            if(plan.Vendor == 0 || plan.Vendor == 7) return;
            var info = new Dictionary<string,object>();
            if(!String.IsNullOrWhiteSpace(cfg.UserName)) info["name"] = cfg.UserName.Trim();
            if(!String.IsNullOrWhiteSpace(cfg.UserRole)) info["role"] = cfg.UserRole.Trim();
            if(!String.IsNullOrWhiteSpace(cfg.UserPreferences)) info["preferences"] = cfg.UserPreferences.Trim();
            if(info.Count > 0) request["user_profile"] = info;
        });
    }

    async Task Check_UserProfile(){
        string sn = cfg.UserName, sr = cfg.UserRole, sp = cfg.UserPreferences;
        try{
            cfg.UserName = "Balaji";
            cfg.UserRole = "Developer";
            cfg.UserPreferences = "Short clear answers";
            var fields = new Dictionary<string,object>();
            foreach(var fill in requestHooks) fill(new RunPlan{Vendor=1}, fields);
            if(!fields.ContainsKey("user_profile"))
                throw new Exception("User profile was not added to the request");
        }finally{
            cfg.UserName = sn;
            cfg.UserRole = sr;
            cfg.UserPreferences = sp;
        }
        await Task.Yield();
    }
}
