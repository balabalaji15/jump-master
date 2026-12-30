using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using System.Windows.Controls;

// Custom voice command aliases (req #22): lets the person define shorthand
// trigger phrases mapped to actions, one per line as "trigger = action".
partial class Desktop {
    public partial class Profile { public string VoiceAliasesText = ""; }

    TextBox voiceAliasesBox;

    static Dictionary<string,object> ParseVoiceAliases(string raw){
        var map = new Dictionary<string,object>(StringComparer.OrdinalIgnoreCase);
        if(String.IsNullOrWhiteSpace(raw)) return map;
        foreach(string line in raw.Split(new[]{'\r','\n'}, StringSplitOptions.RemoveEmptyEntries)){
            int eq = line.IndexOf('=');
            if(eq <= 0 || eq >= line.Length - 1) continue;
            string key = line.Substring(0, eq).Trim();
            string val = line.Substring(eq + 1).Trim();
            if(key.Length > 0 && val.Length > 0 && key.Length <= 48 && val.Length <= 160 && map.Count < 20)
                map[key] = val;
        }
        return map;
    }

    void Init_VoiceAliases(){
        AddSettingsSection("Voice commands", 316, delegate{
            voiceAliasesBox = Ui.TextArea("Custom voice commands", 4);
            return Ui.Rows(
                Ui.Field("Custom voice commands", voiceAliasesBox,
                    Ui.Note("One per line, using trigger = action. Up to 20 entries.")));
        },
        delegate(Profile p){
            voiceAliasesBox.Text = p.VoiceAliasesText ?? "";
        },
        delegate(Profile p){
            p.VoiceAliasesText = (voiceAliasesBox.Text ?? "").Trim();
        },
        null);

        AddRequestFields(delegate(RunPlan plan, Dictionary<string,object> request){
            if(plan.Vendor == 0 || plan.Vendor == 7) return;
            var map = ParseVoiceAliases(cfg.VoiceAliasesText);
            if(map.Count > 0) request["voice_aliases"] = map;
        });
    }

    async Task Check_VoiceAliases(){
        string saved = cfg.VoiceAliasesText;
        try{
            cfg.VoiceAliasesText = "clean desk = sort my downloads folder";
            var map = ParseVoiceAliases(cfg.VoiceAliasesText);
            if(map.Count != 1 || !map.ContainsKey("clean desk"))
                throw new Exception("Voice alias parser did not read the entry");
            var fields = new Dictionary<string,object>();
            foreach(var fill in requestHooks) fill(new RunPlan{Vendor=1}, fields);
            if(!fields.ContainsKey("voice_aliases"))
                throw new Exception("Voice aliases were not added to the request");
        }finally{
            cfg.VoiceAliasesText = saved;
        }
        await Task.Yield();
    }
}
