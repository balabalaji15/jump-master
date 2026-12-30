using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using System.Windows.Controls;

// Talking skills: habits the person turns on for working with Jump Master in
// conversation. They reach the worker as request field "skills"
// (pc/freefall_pc/features/skills.py), which adds them to the brain's memory
// text for the planner and Live voice. They guide wording only: they never
// approve a step, skip a confirmation, change the mode or widen what is shared.
partial class Desktop {
    public partial class Profile {
        public bool SkillClarify, SkillOutline, SkillCheckBack, SkillRecap, SkillTeach;
    }

    CheckBox skillClarify, skillOutline, skillCheckBack, skillRecap, skillTeach;

    static string[] ChosenSkills(Profile p){
        var list=new List<string>();
        if(p.SkillClarify)list.Add("clarify");
        if(p.SkillOutline)list.Add("outline");
        if(p.SkillCheckBack)list.Add("check_back");
        if(p.SkillRecap)list.Add("recap");
        if(p.SkillTeach)list.Add("teach");
        return list.ToArray();
    }

    void Init_Skills(){
        AddSettingsSection("Talking skills",304,delegate{
            skillClarify=Ui.Toggle("Ask one short question when a request is unclear");
            skillOutline=Ui.Toggle("Say the plan in a line before a task with several steps");
            skillCheckBack=Ui.Toggle("Say what will happen before a step that cannot be undone");
            skillRecap=Ui.Toggle("Say what was done when a task ends");
            skillTeach=Ui.Toggle("Name the next step in Guide mode");
            return Ui.Rows(skillClarify,skillOutline,skillCheckBack,skillRecap,skillTeach,
                Ui.Note("These shape how the model talks with you. They never approve a step or skip a check."));
        },
        delegate(Profile p){
            skillClarify.IsChecked=p.SkillClarify;skillOutline.IsChecked=p.SkillOutline;skillCheckBack.IsChecked=p.SkillCheckBack;
            skillRecap.IsChecked=p.SkillRecap;skillTeach.IsChecked=p.SkillTeach;
        },
        delegate(Profile p){
            p.SkillClarify=skillClarify.IsChecked==true;p.SkillOutline=skillOutline.IsChecked==true;
            p.SkillCheckBack=skillCheckBack.IsChecked==true;p.SkillRecap=skillRecap.IsChecked==true;p.SkillTeach=skillTeach.IsChecked==true;
        },
        null);

        AddRequestFields(delegate(RunPlan plan,Dictionary<string,object> request){
            if(plan.Vendor==0 || plan.Vendor==7)return;
            var chosen=ChosenSkills(cfg);
            if(chosen.Length>0)request["skills"]=chosen;
        });
    }

    async Task Check_Skills(){
        bool a=cfg.SkillClarify,b=cfg.SkillOutline,c=cfg.SkillCheckBack,d=cfg.SkillRecap,e=cfg.SkillTeach;
        try{
            Func<RunPlan,Dictionary<string,object>> request=delegate(RunPlan plan){
                var fields=new Dictionary<string,object>();
                foreach(var fill in requestHooks)fill(plan,fields);
                return fields;
            };
            cfg.SkillClarify=cfg.SkillOutline=cfg.SkillCheckBack=cfg.SkillRecap=cfg.SkillTeach=false;
            if(request(new RunPlan{Vendor=1}).ContainsKey("skills"))throw new Exception("No talking skills must send nothing");
            cfg.SkillClarify=true;cfg.SkillRecap=true;cfg.SkillTeach=true;
            object value;
            var sent=request(new RunPlan{Vendor=1});
            if(!sent.TryGetValue("skills",out value))throw new Exception("The talking skills were not sent");
            var chosen=String.Join(",",(string[])value);
            if(chosen!="clarify,recap,teach")throw new Exception("The wrong talking skills were sent: "+chosen);
            if(request(new RunPlan{Vendor=0}).ContainsKey("skills"))throw new Exception("Talking skills were sent with the demo");
            if(request(new RunPlan{Vendor=7}).ContainsKey("skills"))throw new Exception("Talking skills were sent with local commands");
        }finally{
            cfg.SkillClarify=a;cfg.SkillOutline=b;cfg.SkillCheckBack=c;cfg.SkillRecap=d;cfg.SkillTeach=e;
        }
        await Task.Yield();
    }
}
