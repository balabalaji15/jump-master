using System;
using System.Text.RegularExpressions;

// Pure rules for OpenCode delegation (pc/freefall_pc/features/delegate.py, features/Delegation.cs):
// which home-screen sentences go to a coding agent instead of the desktop, which agent a sentence
// names, and the words the overlay HUD and the background-task monitor show. No WPF here, so
// pc/check/websearch checks the same C# 5 source the app compiles.
static class DelegationRules {
    public const int RetryMax=3;
    public static readonly string[] AgentChoices={"auto","opencode","codex","aider"};
    static readonly RegexOptions Opt=RegexOptions.IgnoreCase|RegexOptions.CultureInvariant;
    static readonly TimeSpan Wait=TimeSpan.FromMilliseconds(120);

    // Delegation asked for by name: "delegate this", "use OpenCode", "ask a coding agent".
    static readonly Regex Explicit=new Regex(
        @"\bdelegate\b|\bhand\s+(?:this\s+|it\s+)?(?:off|over)\b"+
        @"|\b(?:use|ask|have|let|via|with)\s+(?:the\s+)?(?:opencode|open\s+code|codex|aider)\b"+
        @"|\b(?:ask|have|let|use)\s+(?:a|an|the|your)?\s*(?:open[- ]source\s+)?coding\s+(?:agent|assistant)\b"+
        @"|^(?:please\s+)?(?:opencode|aider)\b[,:]?\s+(?:build|create|make|fix|write|add|run|do)\b",Opt,Wait);
    // Software work: a build verb and a software noun.
    static readonly Regex CodeWork=new Regex(
        @"\b(?:build|create|make|develop|implement|write|design|scaffold|rewrite|refactor|debug|fix|add|ship|finish|complete|improve|optimize|optimise)\b"+
        @"[\s\S]{0,140}?\b(?:app|application|website|web\s+site|web\s+app|api|rest\s+api|backend|back[- ]end|front[- ]end|frontend|cli|command[- ]line\s+tool|script|program|function|bot|tool|library|plugin|dashboard|game|browser\s+extension|package|service|server|module|component|database|schema|codebase|repository|repo|tests?|test\s+suite|unit\s+tests?|automation)\b",
        Opt,Wait);
    // Documents and desktop jobs another feature owns, or that are not software work.
    static readonly Regex NotDocument=new Regex(
        @"\b(?:slide|slides|slide\s+deck|presentation|spreadsheet|excel|workbook|calendar|email|e-mail|mail|letter|essay|recipe|shopping|to[- ]do|diagram|chart|poster|flyer|invoice|report|screenshot|screenshots|pdf|word\s+document|table)\b",
        Opt,Wait);
    // Debugging, fixing and reviewing code.
    static readonly Regex CodeBug=new Regex(
        @"\b(?:debug|diagnose|refactor|review|audit|trace|fix|repair|investigate)\b"+
        @"[\s\S]{0,90}?\b(?:code|codebase|repo|repository|project|script|function|class|module|tests?|unit\s+tests?|stack\s+trace|build|compile|lint|error|bug|crash|exception|component|program|app|api|backend|frontend|database|query|algorithm)\b"+
        @"|\b(?:stack\s+trace|traceback|failing\s+tests?|tests?\s+(?:are\s+)?failing|build\s+(?:error|fails?|is\s+broken)|compile\s+error|merge\s+conflict|regression)\b",
        Opt,Wait);
    // Research that reads several sources and weighs them.
    static readonly Regex DeepResearch=new Regex(
        @"\b(?:deep|thorough|multi[- ]source|comprehensive|in[- ]depth|detailed)\s+(?:research|investigation|review|analysis|comparison)\b"+
        @"|\bresearch\b[\s\S]{0,90}?\b(?:sources|papers|literature|market|competitors|alternatives|options|compare|comparison|libraries|frameworks|tools|platforms|products?|providers?)\b"+
        @"|\bcompare\b[\s\S]{0,70}?\b(?:libraries|frameworks|tools|options|approaches|solutions|platforms|databases?|providers?|languages?)\b",
        Opt,Wait);
    static readonly Regex MultiStep=new Regex(
        @"\b(?:step[- ]by[- ]step|end[- ]to[- ]end|multi[- ]step|with\s+tests?|production[- ]ready|from\s+scratch)\b",
        Opt,Wait);

    // True when the sentence should be handed to a coding agent. Other home-screen features run before this.
    public static bool ShouldDelegate(string text){
        string s=(text??"").Trim();
        if(s.Length<8)return false;
        if(Explicit.IsMatch(s))return true;
        bool work=CodeWork.IsMatch(s) && !NotDocument.IsMatch(s);
        if(work)return true;
        if(CodeBug.IsMatch(s))return true;
        if(DeepResearch.IsMatch(s))return true;
        return s.Length>=60 && MultiStep.IsMatch(s) && (work || CodeBug.IsMatch(s));
    }

    // The agent the sentence names, or "auto" for the first one found on this PC.
    public static string AgentFromText(string text){
        string s=(text??"").ToLowerInvariant();
        if(Regex.IsMatch(s,@"\b(?:opencode|open\s+code)\b"))return "opencode";
        if(Regex.IsMatch(s,@"\baider\b"))return "aider";
        if(Regex.IsMatch(s,@"\bcodex\b"))return "codex";
        return "auto";
    }

    public static string AgentName(string agent){
        if(agent=="opencode")return "OpenCode";
        if(agent=="codex")return "Codex";
        if(agent=="aider")return "Aider";
        return "Coding agent";
    }

    // Collapse runs of spaces and cut to `max` characters without adding an ellipsis.
    public static string Shorten(string text,int max){
        if(String.IsNullOrEmpty(text))return "";
        string s=Regex.Replace(text.Trim(),@"\s+"," ");
        return max>0 && s.Length>max?s.Substring(0,max):s;
    }

    public static string RetryLabel(int retry){
        int n=Math.Max(1,Math.Min(RetryMax,retry));
        return "Retry "+n+"/"+RetryMax;
    }

    public static string PillText(string agent,string status){
        string who=(agent??"").Trim();
        if(who=="" || who=="auto")who="Coding agent";
        return who+" "+((status??"").Trim()==""?"WORKING":status.Trim());
    }

    public static bool IsActive(string status){
        return !(status=="DONE" || status=="ERROR");
    }

    // The line under the state: the step when the worker sent one, else its progress hint.
    public static string DetailLine(string step,string hint){
        string a=(step??"").Trim(), b=(hint??"").Trim();
        return a!=""?a:b;
    }

    public static string DefaultHint(string status){
        if(status=="THINKING")return "Planning the next step.";
        if(status=="SEARCHING")return "Looking through the project.";
        if(status=="DELEGATING")return "Starting the coding agent.";
        if(status=="VERIFYING")return "Checking the result.";
        if(status=="DONE")return "Finished.";
        if(status=="ERROR")return "The delegated task did not finish.";
        return "Working on the task.";
    }

    public static string LogEntry(string time,string status,string text){
        string t=(time??"").Trim(), s=(status??"").Trim(), x=Shorten(text,DelegationRulesMax.LogLine);
        if(s!="")return "["+(t==""?"--:--:--":t)+"] "+s+"  "+x;
        return "["+(t==""?"--:--:--":t)+"] "+x;
    }

    // The folder a delegated task works in when the person did not name one.
    public static string DefaultFolder(string documents,string home){
        if(!String.IsNullOrWhiteSpace(documents))return documents.Trim();
        return String.IsNullOrWhiteSpace(home)?"":home.Trim();
    }
}

// Lengths shared by the rules and their checks, kept out of the layout tokens.
static class DelegationRulesMax {
    public const int LogLine=400;
}
