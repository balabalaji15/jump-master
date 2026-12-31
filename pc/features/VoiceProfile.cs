using System;
using System.Collections.Generic;
using System.Linq;
using System.Speech.Synthesis;
using System.Threading.Tasks;
using System.Windows.Controls;
using System.Windows.Media;

// Voice profile: explicit Windows voice, pitch and speed, plus Smart Noise
// Cancellation for speech recognition. ReadAloud (Native.cs) applies the
// profile through VoiceProfileRules (SoundRules.cs). A session keeps the voice
// it started with unless the person explicitly saves a different one.
partial class Desktop {
    public partial class Profile {
        public string VoiceName = "";
        public int VoicePitch = 0;
        public int VoiceSpeed = 0;
        public bool SmartNoise = true;
    }

    ComboBox voiceChoice;
    Slider voicePitch, voiceSpeed;
    TextBlock voicePitchValue, voiceSpeedValue;
    CheckBox smartNoiseToggle;
    string lockedVoiceName = "";

    static string[] VoiceNames(){
        var names = new List<string>();
        try{
            using(var synth = new SpeechSynthesizer())
            foreach(var v in synth.GetInstalledVoices()){
                if(v == null || !v.Enabled) continue;
                string name = v.VoiceInfo.Name;
                if(!String.IsNullOrWhiteSpace(name) && !names.Contains(name)) names.Add(name);
            }
        }catch(Exception){}
        return names.ToArray();
    }
    static string[] VoiceChoices(){
        var names = VoiceNames();
        var items = new List<string>{"System default"};
        foreach(var name in names) items.Add(name);
        return items.ToArray();
    }
    void Init_VoiceProfile(){
        AddSettingsSection("Voice profile",214,delegate{
            voiceChoice = Ui.Choice("Voice", VoiceChoices());
            voicePitch = new Slider{Minimum=VoiceProfileRules.Min,Maximum=VoiceProfileRules.Max,SmallChange=1,LargeChange=5,
                TickFrequency=5,IsSnapToTickEnabled=true,Value=0};
            voiceSpeed = new Slider{Minimum=VoiceProfileRules.Min,Maximum=VoiceProfileRules.Max,SmallChange=1,LargeChange=5,
                TickFrequency=5,IsSnapToTickEnabled=true,Value=0};
            voicePitchValue = Ui.Note("");
            voiceSpeedValue = Ui.Note("");
            voicePitch.ValueChanged += delegate{ShowVoiceValues();};
            voiceSpeed.ValueChanged += delegate{ShowVoiceValues();};
            smartNoiseToggle = Ui.Toggle("Noise cancellation for speech recognition");
            return Ui.Rows(
                Ui.Field("Voice", voiceChoice, Ui.Note("Used for replies read aloud. Skyfall keeps this voice for the session unless you save another one.")),
                Ui.Field("Pitch", voicePitch, voicePitchValue),
                Ui.Field("Speed", voiceSpeed, voiceSpeedValue),
                smartNoiseToggle,
                Ui.Note("Noise cancellation filters steady background noise from Windows dictation, offline dictation and Live voice."));
        },
        delegate(Profile p){
            var names = VoiceNames();
            int at = Array.IndexOf(names, p.VoiceName ?? "");
            voiceChoice.SelectedIndex = at >= 0 ? at + 1 : 0;
            voicePitch.Value = VoiceProfileRules.Clamp(p.VoicePitch);
            voiceSpeed.Value = VoiceProfileRules.Clamp(p.VoiceSpeed);
            smartNoiseToggle.IsChecked = p.SmartNoise;
            ShowVoiceValues();
        },
        delegate(Profile p){
            int at = voiceChoice.SelectedIndex;
            var names = VoiceNames();
            p.VoiceName = at > 0 && at - 1 < names.Length ? names[at - 1] : "";
            p.VoicePitch = VoiceProfileRules.Clamp((int)Math.Round(voicePitch.Value));
            p.VoiceSpeed = VoiceProfileRules.Clamp((int)Math.Round(voiceSpeed.Value));
            p.SmartNoise = smartNoiseToggle.IsChecked == true;
        },
        null);

        SettingsSaved += delegate{
            lockedVoiceName = "";
            if(liveNoise != null) liveNoise.Enabled = cfg.SmartNoise;
        };
    }
    void ShowVoiceValues(){
        if(voicePitchValue != null) voicePitchValue.Text = VoiceProfileRules.Describe((int)Math.Round(voicePitch.Value), (int)Math.Round(voiceSpeed.Value));
        if(voiceSpeedValue != null) voiceSpeedValue.Text = VoiceProfileRules.Describe((int)Math.Round(voicePitch.Value), (int)Math.Round(voiceSpeed.Value));
    }
    // Keep one voice for the whole session; a configured voice is chosen once it exists.
    void EnsureVoiceProfile(SpeechSynthesizer synth){
        try{
            var names = VoiceNames();
            string wanted = cfg.VoiceName ?? "";
            string pick = "";
            if(lockedVoiceName.Length > 0 && names.Contains(lockedVoiceName)) pick = lockedVoiceName;
            else if(wanted.Length > 0 && names.Contains(wanted)) pick = wanted;
            else if(names.Length > 0) pick = names[0];
            if(pick.Length > 0 && pick != lockedVoiceName){
                synth.SelectVoice(pick);
                lockedVoiceName = pick;
            }
        }catch(Exception){}
    }
    void SpeakWithVoiceProfile(SpeechSynthesizer synth,string text){
        EnsureVoiceProfile(synth);
        try{
            string ssml = VoiceProfileRules.BuildSsml(text, cfg.VoicePitch, cfg.VoiceSpeed);
            synth.SpeakSsmlAsync(ssml);
        }catch(Exception){
            synth.Rate = VoiceProfileRules.SapiRate(cfg.VoiceSpeed);
            synth.SpeakAsync(text);
        }
    }
    async Task Check_VoiceProfile(){
        SoundRuleChecks.Run(delegate(bool ok,string what){ if(!ok) throw new Exception("Sound rules: " + what); });
        var fresh = new Profile();
        if(fresh.SmartNoise != true || fresh.VoicePitch != 0 || fresh.VoiceSpeed != 0 || fresh.VoiceName != "")
            throw new Exception("Voice profile defaults are wrong");
        var copy = json.Deserialize<Profile>(json.Serialize(new Profile{VoiceName="Test voice",VoicePitch=20,VoiceSpeed=-15,SmartNoise=false}));
        if(copy.VoiceName != "Test voice" || copy.VoicePitch != 20 || copy.VoiceSpeed != -15 || copy.SmartNoise)
            throw new Exception("Voice profile settings were not saved");
        if(!json.Deserialize<Profile>("{}").SmartNoise) throw new Exception("Noise cancellation must default on");
        await Task.Yield();
    }
}
