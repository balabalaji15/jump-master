using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using System.Windows.Controls;

// OpenAI reply options: reasoning effort and reply detail for the OpenAI
// Responses model. They reach the worker as request field "openai_extras"
// (pc/freefall_pc/features/openai_extras.py) only when the OpenAI service is
// chosen. They change how much the model thinks and writes; confirmation,
// mode, scope and what is shared stay the same.
partial class Desktop {
    public partial class Profile {
        public string OpenAiReasoning="", OpenAiVerbosity="";
    }

    static readonly string[] OpenAiLevels={"","low","medium","high"};
    static readonly string[] OpenAiLevelNames={"Default","Low","Medium","High"};
    ComboBox openAiReasoning, openAiVerbosity;

    void Init_OpenAiExtras(){
        AddSettingsSection("OpenAI reply options",132,delegate{
            openAiReasoning=Ui.Choice("Reasoning effort",OpenAiLevelNames);
            openAiVerbosity=Ui.Choice("Reply detail",OpenAiLevelNames);
            return Ui.Rows(
                Ui.Field("Reasoning effort",openAiReasoning),
                Ui.Field("Reply detail",openAiVerbosity),
                Ui.Note("Used only when the OpenAI model service is chosen. Higher reasoning takes more time and care; higher detail gives longer replies."));
        },
        delegate(Profile p){
            openAiReasoning.SelectedIndex=Math.Max(0,Array.IndexOf(OpenAiLevels,p.OpenAiReasoning??""));
            openAiVerbosity.SelectedIndex=Math.Max(0,Array.IndexOf(OpenAiLevels,p.OpenAiVerbosity??""));
        },
        delegate(Profile p){
            p.OpenAiReasoning=OpenAiLevels[Math.Max(0,openAiReasoning.SelectedIndex)];
            p.OpenAiVerbosity=OpenAiLevels[Math.Max(0,openAiVerbosity.SelectedIndex)];
        },
        null);

        AddRequestFields(delegate(RunPlan plan,Dictionary<string,object> request){
            if(plan.Vendor!=1)return;
            var extras=new Dictionary<string,object>();
            if(cfg.OpenAiReasoning!="")extras["reasoning"]=cfg.OpenAiReasoning;
            if(cfg.OpenAiVerbosity!="")extras["verbosity"]=cfg.OpenAiVerbosity;
            if(extras.Count>0)request["openai_extras"]=extras;
        });
    }

    async Task Check_OpenAiExtras(){
        string sr=cfg.OpenAiReasoning,sv=cfg.OpenAiVerbosity;
        try{
            Func<RunPlan,Dictionary<string,object>> request=delegate(RunPlan plan){
                var fields=new Dictionary<string,object>();
                foreach(var fill in requestHooks)fill(plan,fields);
                return fields;
            };
            cfg.OpenAiReasoning="";cfg.OpenAiVerbosity="";
            if(request(new RunPlan{Vendor=1}).ContainsKey("openai_extras"))throw new Exception("Default OpenAI options must send nothing");
            cfg.OpenAiReasoning="high";cfg.OpenAiVerbosity="low";
            object value;
            var sent=request(new RunPlan{Vendor=1});
            if(!sent.TryGetValue("openai_extras",out value))throw new Exception("OpenAI reply options were not sent");
            var extras=(Dictionary<string,object>)value;
            if((string)extras["reasoning"]!="high" || (string)extras["verbosity"]!="low")throw new Exception("The wrong OpenAI reply options were sent");
            if(request(new RunPlan{Vendor=3}).ContainsKey("openai_extras"))throw new Exception("OpenAI reply options were sent to another service");
            if(request(new RunPlan{Vendor=0}).ContainsKey("openai_extras"))throw new Exception("OpenAI reply options were sent with the demo");
        }finally{cfg.OpenAiReasoning=sr;cfg.OpenAiVerbosity=sv;}
        await Task.Yield();
    }
}
