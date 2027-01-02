using System;
using System.Threading.Tasks;

// Wires the Skyfall v2.1 left sidebar navigation rail and centered search pill
// in Main.xaml to Skyfall's existing views, settings, Arise notes, and Upgrade.
partial class Desktop {
    void Init_SidebarNav(){
        if(NavSearch != null) NavSearch.Click += delegate{ OpenQuickPalette(); };
        if(NavNewChat != null) NavNewChat.Click += delegate{ NewChat(); ReturnHome(); };
        if(NavHome != null) NavHome.Click += delegate{ ReturnHome(); };
        if(NavVoice != null) NavVoice.Click += delegate{ Edit(); };
        if(NavAppearance != null) NavAppearance.Click += delegate{ Edit(); };
        if(NavPrivacy != null) NavPrivacy.Click += delegate{ Edit(); };
        if(NavArise != null) NavArise.Click += delegate{ OpenAriseViewer(); };
        if(NavHistory != null) NavHistory.Click += delegate{ OpenAriseViewer(); };
        if(NavMacros != null) NavMacros.Click += delegate{ Edit(); };
        if(NavUpgrade != null) NavUpgrade.Click += delegate{
            ReturnHome();
            Prompt.Text = "Upgrade";
            Prompt.Focus();
        };
    }

    async Task Check_SidebarNav(){
        await Task.Yield();
    }
}
