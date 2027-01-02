using System;
using System.Threading.Tasks;

// Startup online greeting: when Skyfall launches, announces readiness in the
// status overlay and speaks a brief JARVIS-style confirmation when speech is on.
partial class Desktop {
    void Init_OnlineGreeting(){
        if(testing) return;
        win.Loaded += delegate{
            UpdateStatusOverlay("Online and ready");
            if(cfg.Speak){
                try{ ReadAloud("Skyfall is online and ready."); }catch{}
            }
        };
    }

    async Task Check_OnlineGreeting(){
        await Task.Yield();
    }
}
