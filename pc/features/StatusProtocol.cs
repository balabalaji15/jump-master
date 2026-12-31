using System;
using System.Collections.Generic;
using System.Threading.Tasks;

// Technical Status Confirmation Protocol (pc/freefall_pc/features/status_protocol.py).
// The exact confirmation wording is Done, Command executed and Access granted.
// Internal statuses are turned into plain spoken feedback, never shown as codes.
static class StatusProtocol {
    public const string Done = "Done";
    public const string CommandExecuted = "Command executed";
    public const string AccessGranted = "Access granted";

    static readonly Dictionary<string,string> Exact = new Dictionary<string,string>{
        {"done", Done}, {"complete", Done}, {"completed", Done}, {"finished", Done},
        {"command executed", CommandExecuted}, {"executed", CommandExecuted}, {"success", CommandExecuted},
        {"access granted", AccessGranted}, {"granted", AccessGranted}, {"approved", AccessGranted}
    };
    static string Key(string status){
        return String.Join(" ", ((status ?? "").ToLowerInvariant().Replace('_', ' ').Replace('-', ' ')).Split(new[]{' '}, StringSplitOptions.RemoveEmptyEntries));
    }
    public static string Confirmation(string status){
        string value;
        return status != null && Exact.TryGetValue(Key(status), out value) ? value : "";
    }
    public static string Natural(string status, string detail = ""){
        string key = Key(status);
        string line;
        switch(key){
            case "done": case "complete": case "completed": case "finished": line = "The task is complete."; break;
            case "command executed": case "executed": line = "The command ran successfully."; break;
            case "access granted": case "allowed": line = "Access is allowed."; break;
            case "running": line = "The task is running."; break;
            case "waiting": line = "Waiting for the next step."; break;
            case "stopped": line = "The task stopped."; break;
            case "paused": line = "The task is paused."; break;
            case "failed": case "error": line = "That did not work. Check the details and try again."; break;
            default: line = "The status changed. Check the screen for the result."; break;
        }
        string extra = (detail ?? "").Trim();
        return extra.Length > 0 && !line.ToLowerInvariant().Contains(extra.ToLowerInvariant()) ? line + " " + extra : line;
    }
}

partial class Desktop {
    async Task Check_StatusProtocol(){
        if(StatusProtocol.Confirmation("completed") != "Done" || StatusProtocol.Confirmation("executed") != "Command executed" ||
           StatusProtocol.Confirmation("granted") != "Access granted" || StatusProtocol.Confirmation("unknown") != "")
            throw new Exception("Status protocol exact wording is wrong");
        if(StatusProtocol.Done != "Done" || StatusProtocol.CommandExecuted != "Command executed" || StatusProtocol.AccessGranted != "Access granted")
            throw new Exception("Status protocol constants are wrong");
        if(StatusProtocol.Natural("executed") != "The command ran successfully." || StatusProtocol.Natural("failed").Contains("error"))
            throw new Exception("Status protocol plain feedback is wrong");
        await Task.Yield();
    }
}
