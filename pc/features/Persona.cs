using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using System.Windows.Controls;

// Reply style: the person's choice of tone, length and a few words of their own.
// It reaches the worker as request field "persona" (pc/freefall_pc/features/persona.py),
// which adds it to the brain's memory text for the planner and Live voice. It is
// guidance for wording only: it never approves a step, changes the mode or widens
// what is shared.
partial class Desktop {
    public partial class Profile {
        public string PersonaPreset="", PersonaLength="", PersonaHumor="", PersonaVoice="", PersonaTraits="";
    }

    static readonly string[] PersonaPresets={"","friendly","warm","concise","formal","playful"};
    static readonly string[] PersonaPresetNames={"No preference","Friendly","Warm and direct","Concise","Formal","Playful"};
    static readonly string[] PersonaLengths={"","short","balanced","detailed"};
    static readonly string[] PersonaLengthNames={"No preference","Short","Balanced","Detailed"};
    static readonly string[] PersonaVoices={"","friendly","calm","lively","professional"};
    static readonly string[] PersonaVoiceNames={"No preference","Friendly","Calm","Lively","Professional"};
    ComboBox personaPreset, personaLength, personaVoice;
    CheckBox personaHumor;
    TextBox personaTraits;

    void Init_Persona(){
        AddSettingsSection("Reply style",302,delegate{
            personaPreset=Ui.Choice("Reply style",PersonaPresetNames);
            personaLength=Ui.Choice("Reply length",PersonaLengthNames);
            personaVoice=Ui.Choice("Voice reply tone",PersonaVoiceNames);
            personaHumor=Ui.Toggle("Light humor when it fits");
            personaTraits=Ui.TextField("Your own style words",240);
            return Ui.Rows(
                Ui.Field("Reply style",personaPreset),
                Ui.Field("Reply length",personaLength),
                Ui.Field("Voice reply tone",personaVoice,Ui.Note("Used for spoken replies in Live voice.")),
                personaHumor,
                Ui.Field("Your own style words",personaTraits,Ui.Note("A few words, like short sentences and no jargon. Sent to the model with each task.")));
        },
        delegate(Profile p){
            personaPreset.SelectedIndex=Math.Max(0,Array.IndexOf(PersonaPresets,p.PersonaPreset??""));
            personaLength.SelectedIndex=Math.Max(0,Array.IndexOf(PersonaLengths,p.PersonaLength??""));
            personaVoice.SelectedIndex=Math.Max(0,Array.IndexOf(PersonaVoices,p.PersonaVoice??""));
            personaHumor.IsChecked=p.PersonaHumor=="light";
            personaTraits.Text=p.PersonaTraits??"";
        },
        delegate(Profile p){
            p.PersonaPreset=PersonaPresets[Math.Max(0,personaPreset.SelectedIndex)];
            p.PersonaLength=PersonaLengths[Math.Max(0,personaLength.SelectedIndex)];
            p.PersonaVoice=PersonaVoices[Math.Max(0,personaVoice.SelectedIndex)];
            p.PersonaHumor=personaHumor.IsChecked==true?"light":"";
            p.PersonaTraits=(personaTraits.Text??"").Trim();
        },
        delegate{
            return (personaTraits.Text??"").Trim().Length>240?"Keep your own style words under 240 characters.":null;
        });

        AddRequestFields(delegate(RunPlan plan,Dictionary<string,object> request){
            if(plan.Vendor==0 || plan.Vendor==7)return;
            var style=new Dictionary<string,object>();
            if(cfg.PersonaPreset!="")style["preset"]=cfg.PersonaPreset;
            if(cfg.PersonaLength!="")style["length"]=cfg.PersonaLength;
            if(cfg.PersonaHumor!="")style["humor"]=cfg.PersonaHumor;
            if(cfg.PersonaVoice!="")style["voice"]=cfg.PersonaVoice;
            if(!String.IsNullOrWhiteSpace(cfg.PersonaTraits))style["traits"]=cfg.PersonaTraits.Trim();
            if(style.Count>0)request["persona"]=style;
        });
    }

    async Task Check_Persona(){
        string savedPreset=cfg.PersonaPreset,savedLength=cfg.PersonaLength,savedHumor=cfg.PersonaHumor,savedVoice=cfg.PersonaVoice,savedTraits=cfg.PersonaTraits;
        try{
            Func<RunPlan,Dictionary<string,object>> request=delegate(RunPlan plan){
                var fields=new Dictionary<string,object>();
                foreach(var fill in requestHooks)fill(plan,fields);
                return fields;
            };
            cfg.PersonaPreset="";cfg.PersonaLength="";cfg.PersonaHumor="";cfg.PersonaVoice="";cfg.PersonaTraits="";
            if(request(new RunPlan{Vendor=1}).ContainsKey("persona"))throw new Exception("An unset reply style must send nothing");
            cfg.PersonaPreset="friendly";cfg.PersonaLength="short";cfg.PersonaHumor="light";cfg.PersonaVoice="friendly";cfg.PersonaTraits="Keep it simple";
            object value;
            var sent=request(new RunPlan{Vendor=1});
            if(!sent.TryGetValue("persona",out value))throw new Exception("The reply style was not sent");
            var style=(Dictionary<string,object>)value;
            if((string)style["preset"]!="friendly" || (string)style["length"]!="short" || (string)style["humor"]!="light" ||
               (string)style["voice"]!="friendly" || (string)style["traits"]!="Keep it simple")throw new Exception("The wrong reply style was sent");
            if(request(new RunPlan{Vendor=0}).ContainsKey("persona"))throw new Exception("A reply style was sent with the demo");
            if(request(new RunPlan{Vendor=7}).ContainsKey("persona"))throw new Exception("A reply style was sent with local commands");
        }finally{
            cfg.PersonaPreset=savedPreset;cfg.PersonaLength=savedLength;cfg.PersonaHumor=savedHumor;cfg.PersonaVoice=savedVoice;cfg.PersonaTraits=savedTraits;
        }
        await Task.Yield();
    }
}
