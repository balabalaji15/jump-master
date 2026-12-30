using System;
using System.Collections.Generic;
using System.Globalization;
using System.Threading.Tasks;
using System.Windows.Controls;

// Local time and region awareness (req #33): sends the user's current local
// date, time, time zone, UTC offset and region with each model task.
partial class Desktop {
    public partial class Profile { public bool ShareTimeContext = true; }

    CheckBox timeContextToggle;

    void Init_TimeContext(){
        AddSettingsSection("Time and region", 312, delegate{
            timeContextToggle = Ui.Toggle("Share local time and time zone with the model");
            return Ui.Rows(timeContextToggle);
        },
        delegate(Profile p){
            timeContextToggle.IsChecked = p.ShareTimeContext;
        },
        delegate(Profile p){
            p.ShareTimeContext = timeContextToggle.IsChecked == true;
        },
        null);

        AddRequestFields(delegate(RunPlan plan, Dictionary<string,object> request){
            if(plan.Vendor == 0 || plan.Vendor == 7 || !cfg.ShareTimeContext) return;
            DateTimeOffset now = DateTimeOffset.Now;
            string sign = now.Offset < TimeSpan.Zero ? "-" : "+";
            TimeSpan abs = now.Offset.Duration();
            var info = new Dictionary<string,object>();
            info["local_time"] = now.ToString("yyyy-MM-dd HH:mm", CultureInfo.InvariantCulture);
            info["timezone"] = TimeZoneInfo.Local.Id;
            info["utc_offset"] = sign + abs.Hours.ToString("00") + ":" + abs.Minutes.ToString("00");
            info["region"] = CultureInfo.CurrentCulture.Name;
            request["time_context"] = info;
        });
    }

    async Task Check_TimeContext(){
        bool saved = cfg.ShareTimeContext;
        try{
            cfg.ShareTimeContext = true;
            var fields = new Dictionary<string,object>();
            foreach(var fill in requestHooks) fill(new RunPlan{Vendor=1}, fields);
            if(!fields.ContainsKey("time_context"))
                throw new Exception("Time context was not added to the request");
            var demo = new Dictionary<string,object>();
            foreach(var fill in requestHooks) fill(new RunPlan{Vendor=0}, demo);
            if(demo.ContainsKey("time_context"))
                throw new Exception("Time context should not be sent to the demo");
        }finally{
            cfg.ShareTimeContext = saved;
        }
        await Task.Yield();
    }
}
