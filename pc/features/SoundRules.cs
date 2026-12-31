using System;
using System.Text;

// Voice profile and Smart Noise Cancellation rules (pc/features/VoiceProfile.cs,
// Native.cs, LiveAudio.cs, OfflineSpeech.cs). Pure arithmetic and text: compiled
// into the app and into pc/check/live for tests on any OS. C# 5.

static class VoiceProfileRules {
    public const int Min = -50, Max = 50;

    public static int Clamp(int value){
        return value < Min ? Min : value > Max ? Max : value;
    }
    // SAPI SpeechSynthesizer.Rate is -10..10; the slider is -50..50.
    public static int SapiRate(int speed){
        int clamped = Clamp(speed);
        return clamped == 0 ? 0 : (int)Math.Round(clamped / 5.0, MidpointRounding.AwayFromZero);
    }
    public static string Percent(int value){
        int v = Clamp(value);
        return (v > 0 ? "+" : "") + v.ToString(System.Globalization.CultureInfo.InvariantCulture) + "%";
    }
    public static string EscapeXml(string text){
        if(String.IsNullOrEmpty(text)) return "";
        var b = new StringBuilder(text.Length + 16);
        foreach(char c in text){
            switch(c){
                case '&': b.Append("&amp;"); break;
                case '<': b.Append("&lt;"); break;
                case '>': b.Append("&gt;"); break;
                case '"': b.Append("&quot;"); break;
                case '\'': b.Append("&apos;"); break;
                default: b.Append(c); break;
            }
        }
        return b.ToString();
    }
    // SSML for one spoken reply. Pitch and speed are relative percentages; 0 is default.
    public static string BuildSsml(string text,int pitch,int speed){
        string p = Percent(pitch), r = Percent(speed);
        return "<speak version=\"1.0\" xmlns=\"http://www.w3.org/2001/10/synthesis\" xml:lang=\"en-US\">" +
            "<prosody pitch=\"" + p + "\" rate=\"" + r + "\">" + EscapeXml(text) + "</prosody></speak>";
    }
    public static string Describe(int pitch,int speed){
        int p = Clamp(pitch), s = Clamp(speed);
        return "Pitch " + (p > 0 ? "+" : "") + p + "%, speed " + (s > 0 ? "+" : "") + s + "%";
    }
}

// Smart Noise Cancellation: a light adaptive high-pass and expander for PCM16
// microphone chunks. Steady background noise is attenuated while speech (above
// the learned noise floor) passes at full level. State carries across chunks.
sealed class NoiseCancellation {
    const double MinFloor = 20.0, MaxFloor = 800.0, MinGain = 0.14, HighPass = 0.972;
    bool enabled;
    double prevX, prevY, floor = 160.0, gain = 1.0;
    public double LastReductionDb { get; private set; }
    public double NoiseFloor { get { return floor; } }
    public bool Enabled { get { return enabled; } set { enabled = value; if(!value) Reset(); } }

    public NoiseCancellation() : this(true) { }
    public NoiseCancellation(bool on) { enabled = on; }

    public void Reset(){
        prevX = prevY = 0; gain = 1; floor = 160; LastReductionDb = 0;
    }
    public byte[] Process(byte[] pcm){ return Process(pcm, enabled); }
    public byte[] Process(byte[] pcm,bool on){
        if(pcm == null || pcm.Length < 2 || !on) return pcm;
        int n = pcm.Length / 2;
        double sum = 0;
        for(int i = 0; i < n; i++){
            double x = (short)(pcm[2 * i] | (pcm[2 * i + 1] << 8));
            sum += x * x;
        }
        double rms = Math.Sqrt(sum / n);
        // Learn the room level: follow a quieter room down quickly, drift up slowly.
        if(rms < floor) floor = floor * 0.72 + rms * 0.28;
        else floor = floor * 0.95 + rms * 0.05;
        if(floor < MinFloor) floor = MinFloor;
        if(floor > MaxFloor) floor = MaxFloor;
        double threshold = Math.Max(180.0, floor * 2.0);
        double speechStart = Math.Max(140.0, floor * 1.15);
        double target;
        if(rms >= threshold) target = 1.0;
        else if(rms <= speechStart) target = MinGain;
        else target = MinGain + (1.0 - MinGain) * ((rms - speechStart) / (threshold - speechStart));
        bool speech = rms >= threshold;
        gain += (target - gain) * (speech ? 0.65 : 0.22);

        var output = new byte[pcm.Length];
        double outSum = 0;
        for(int i = 0; i < n; i++){
            double x = (short)(pcm[2 * i] | (pcm[2 * i + 1] << 8));
            double y = x - prevX + HighPass * prevY;
            prevX = x; prevY = y;
            double z = y * gain;
            int v = (int)Math.Round(z, MidpointRounding.AwayFromZero);
            if(v > 32767) v = 32767;
            if(v < -32768) v = -32768;
            output[2 * i] = (byte)(v & 0xFF);
            output[2 * i + 1] = (byte)((v >> 8) & 0xFF);
            outSum += (double)v * v;
        }
        if(pcm.Length % 2 == 1) output[pcm.Length - 1] = pcm[pcm.Length - 1];
        double outRms = Math.Sqrt(outSum / n);
        LastReductionDb = rms > 1 && outRms > 1 ? Math.Max(0, Math.Min(40, 20 * Math.Log10(rms / outRms))) : 0;
        return output;
    }
}

// Self-test cases shared with pc/check/live on any OS.
static class SoundRuleChecks {
    public static void Run(Action<bool,string> expect){
        expect(VoiceProfileRules.Clamp(80) == 50 && VoiceProfileRules.Clamp(-80) == -50 && VoiceProfileRules.Clamp(0) == 0,
            "voice profile clamps pitch and speed");
        expect(VoiceProfileRules.SapiRate(0) == 0 && VoiceProfileRules.SapiRate(50) == 10 && VoiceProfileRules.SapiRate(-50) == -10,
            "voice profile maps speed to SAPI rate");
        string ssml = VoiceProfileRules.BuildSsml("a < b & \"c\"", 20, -10);
        expect(ssml.Contains("pitch=\"+20%\"") && ssml.Contains("rate=\"-10%\"") && ssml.Contains("a &lt; b &amp; &quot;c&quot;"),
            "voice profile builds escaped SSML with pitch and speed");
        expect(VoiceProfileRules.Percent(0) == "0%" && VoiceProfileRules.Percent(5) == "+5%",
            "voice profile formats percentages");
        var noise = MakePcm(400, 2500, false);
        var canceller = new NoiseCancellation(true);
        byte[] filtered = canceller.Process(noise);
        double before = Rms(noise), after = Rms(filtered);
        expect(before > 200 && after < before * 0.85, "noise cancellation reduces steady background noise");
        var speech = MakePcm(800, 9000, true);
        canceller.Reset();
        byte[] loud = canceller.Process(speech);
        expect(Rms(loud) > Rms(speech) * 0.45, "noise cancellation keeps speech audible");
        byte[] off = canceller.Process(noise, false);
        expect(off == noise, "noise cancellation off leaves audio untouched");
    }
    static byte[] MakePcm(int count,int amplitude,bool speech){
        var b = new byte[count * 2];
        for(int i = 0; i < count; i++){
            double t = i / 16000.0;
            double v = speech
                ? amplitude * (0.6 * Math.Sin(2 * Math.PI * 220 * t) + 0.4 * Math.Sin(2 * Math.PI * 440 * t))
                : amplitude * Math.Sin(2 * Math.PI * 120 * t);
            int s = (int)Math.Max(-32768, Math.Min(32767, Math.Round(v)));
            b[2 * i] = (byte)(s & 0xFF);
            b[2 * i + 1] = (byte)((s >> 8) & 0xFF);
        }
        return b;
    }
    static double Rms(byte[] pcm){
        int n = pcm.Length / 2;
        double sum = 0;
        for(int i = 0; i < n; i++){
            double v = (short)(pcm[2 * i] | (pcm[2 * i + 1] << 8));
            sum += v * v;
        }
        return n == 0 ? 0 : Math.Sqrt(sum / n);
    }
}
