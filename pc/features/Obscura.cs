using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;

// Fact checking with the built-in Obscura browser (pc/freefall_pc/features/obscura.py).
// The toggle sends request field "obscura". In Live voice the model gets the
// obscura_verify tool (public web results and Wikipedia, or one public page).
// Settings also checks the browser and a fact through bridge.py --query.
partial class Desktop {
    public partial class Profile { public bool UseObscura = true; }

    CheckBox obscuraToggle;
    TextBox obscuraQuery;
    TextBlock obscuraStatus, obscuraAnswer;
    bool obscuraBusy;

    static string ObscuraStatusText(bool found, string version){
        if(!found) return "Built-in browser not found. Check the installed files.";
        if(String.IsNullOrEmpty(version)) return "Built-in browser found, but it did not answer.";
        return "Built-in browser ready. Version " + version + ".";
    }

    void Init_Obscura(){
        AddSettingsSection("Fact checking", 318, delegate{
            obscuraToggle = Ui.Toggle("Check facts with the built-in browser");
            obscuraQuery = Ui.TextField("Fact to check", 300);
            var ask = Ui.Secondary("Check a fact", "Check a fact", async delegate{ await CheckObscuraFact(); });
            ask.HorizontalAlignment = HorizontalAlignment.Left;
            obscuraAnswer = Ui.Note("");
            var manual = new StackPanel();
            manual.Children.Add(ask);
            manual.Children.Add(obscuraAnswer);
            obscuraStatus = Ui.Note("Not checked yet.");
            var check = Ui.Secondary("Check browser", "Check the built-in browser", async delegate{ await CheckObscuraStatus(); });
            check.HorizontalAlignment = HorizontalAlignment.Left;
            var browser = new StackPanel();
            browser.Children.Add(check);
            browser.Children.Add(obscuraStatus);
            return Ui.Rows(
                obscuraToggle,
                Ui.Note("Live voice can look up a fact on the public web before it answers. Nothing from your screen is sent."),
                Ui.Field("Check a fact", obscuraQuery,
                    Ui.Note("Searches public web pages and Wikipedia. Questions leave this PC only when you press the button or Live voice asks.")),
                manual,
                browser);
        },
        delegate(Profile p){
            obscuraToggle.IsChecked = p.UseObscura;
            obscuraAnswer.Text = "";
            obscuraStatus.Text = "Not checked yet.";
        },
        delegate(Profile p){
            p.UseObscura = obscuraToggle.IsChecked == true;
        },
        null);

        AddRequestFields(delegate(RunPlan plan, Dictionary<string,object> request){
            if(plan.Vendor == 0 || plan.Vendor == 7 || !cfg.UseObscura) return;
            request["obscura"] = true;
        });
    }

    async Task CheckObscuraStatus(){
        if(obscuraBusy) return;
        obscuraBusy = true;
        obscuraStatus.Text = "Checking the built-in browser";
        try{
            Dictionary<string,object> answer = await Query("obscura-status");
            object ok, found, version;
            answer.TryGetValue("ok", out ok); answer.TryGetValue("found", out found); answer.TryGetValue("version", out version);
            if(!(ok is bool && (bool)ok)){ obscuraStatus.Text = "Could not check the built-in browser."; return; }
            obscuraStatus.Text = ObscuraStatusText(found is bool && (bool)found, version as string ?? "");
        }catch(Exception){
            obscuraStatus.Text = "Could not check the built-in browser.";
        }finally{
            obscuraBusy = false;
        }
    }

    async Task CheckObscuraFact(){
        if(obscuraBusy) return;
        string claim = (obscuraQuery.Text ?? "").Trim();
        if(claim.Length == 0){ obscuraAnswer.Text = "Enter a fact or question to check."; return; }
        if(claim.Length > 300){ obscuraAnswer.Text = "Keep the fact under 300 characters."; return; }
        obscuraBusy = true;
        obscuraAnswer.Text = "Checking public sources";
        try{
            Dictionary<string,object> answer = await Query("obscura-verify", claim);
            object ok, text, error;
            answer.TryGetValue("ok", out ok);
            if(ok is bool && (bool)ok && answer.TryGetValue("text", out text) && text is string){
                obscuraAnswer.Text = (string)text;
            }else{
                answer.TryGetValue("error", out error);
                obscuraAnswer.Text = (error as string) ?? "Could not check that fact.";
            }
        }catch(Exception){
            obscuraAnswer.Text = "Could not check that fact.";
        }finally{
            obscuraBusy = false;
        }
    }

    async Task Check_Obscura(){
        bool saved = cfg.UseObscura;
        try{
            Func<RunPlan,Dictionary<string,object>> request = delegate(RunPlan plan){
                var fields = new Dictionary<string,object>();
                foreach(var fill in requestHooks) fill(plan, fields);
                return fields;
            };
            cfg.UseObscura = false;
            if(request(new RunPlan{Vendor=1}).ContainsKey("obscura"))
                throw new Exception("No fact checking must send nothing");
            cfg.UseObscura = true;
            object value;
            var sent = request(new RunPlan{Vendor=1});
            if(!sent.TryGetValue("obscura", out value) || !(value is bool) || !(bool)value)
                throw new Exception("The fact checking setting was not sent");
            if(request(new RunPlan{Vendor=0}).ContainsKey("obscura"))
                throw new Exception("Fact checking was sent with the demo");
            if(request(new RunPlan{Vendor=7}).ContainsKey("obscura"))
                throw new Exception("Fact checking was sent with local commands");
            if(ObscuraStatusText(false, "") != "Built-in browser not found. Check the installed files.")
                throw new Exception("Missing browser status wrong");
            if(!ObscuraStatusText(true, "0.3.0").Contains("0.3.0"))
                throw new Exception("Browser version missing from status");
            if(!json.Deserialize<Profile>(json.Serialize(new Profile())).UseObscura)
                throw new Exception("Fact checking setting was not saved");
            if(!json.Deserialize<Profile>("{}").UseObscura)
                throw new Exception("Fact checking setting does not default on");
        }finally{
            cfg.UseObscura = saved;
        }
        await Task.Yield();
    }
}
