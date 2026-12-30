using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using System.Windows.Controls;

// Custom emergency stop voice phrase (req #36). Works alongside Esc twice
// and the built-in stop words in HandsFreeRules.cs and Live voice (emergency_stop.py).
partial class Desktop {
    public partial class Profile { public string EmergencyStopPhrase = ""; }

    TextBox emergencyStopBox;

    void Init_EmergencyStop(){
        Spoken.CustomStopPhrase = cfg.EmergencyStopPhrase ?? "";

        AddSettingsSection("Emergency stop", 308, delegate{
            emergencyStopBox = Ui.TextField("Emergency stop phrase", 60);
            return Ui.Rows(
                Ui.Field("Emergency stop phrase", emergencyStopBox,
                    Ui.Note("Say this phrase to halt Skyfall immediately. Press Esc twice at any time to stop.")));
        },
        delegate(Profile p){
            emergencyStopBox.Text = p.EmergencyStopPhrase ?? "";
        },
        delegate(Profile p){
            p.EmergencyStopPhrase = (emergencyStopBox.Text ?? "").Trim();
            Spoken.CustomStopPhrase = p.EmergencyStopPhrase;
        },
        delegate{
            string val = (emergencyStopBox.Text ?? "").Trim();
            if(val.Length == 0) return null;
            if(val.Length < 2 || val.Length > 60) return "Use a short emergency stop phrase from 2 to 60 characters.";
            return null;
        });

        AddRequestFields(delegate(RunPlan plan, Dictionary<string,object> request){
            if(plan.Vendor == 0 || plan.Vendor == 7) return;
            string phrase = (cfg.EmergencyStopPhrase ?? "").Trim();
            if(phrase.Length >= 2) request["emergency_stop"] = phrase;
        });
    }

    async Task Check_EmergencyStop(){
        string saved = cfg.EmergencyStopPhrase;
        string savedCustom = Spoken.CustomStopPhrase;
        try{
            cfg.EmergencyStopPhrase = "red alert";
            Spoken.CustomStopPhrase = "red alert";
            if(!Spoken.IsStop("red alert")) throw new Exception("Custom emergency stop phrase was not recognized");
            if(!Spoken.IsStop("please red alert now")) throw new Exception("Custom emergency stop phrase inside a sentence was not recognized");
            var fields = new Dictionary<string,object>();
            foreach(var fill in requestHooks) fill(new RunPlan{Vendor=1}, fields);
            if(!fields.ContainsKey("emergency_stop") || (string)fields["emergency_stop"] != "red alert")
                throw new Exception("Emergency stop phrase was not added to the request");
        }finally{
            cfg.EmergencyStopPhrase = saved;
            Spoken.CustomStopPhrase = savedCustom;
        }
        await Task.Yield();
    }
}
