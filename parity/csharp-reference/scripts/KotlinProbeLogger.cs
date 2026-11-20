using System.Collections.Generic;
using Godot;

public partial class KotlinProbeLogger : Logger
{
    private const string Stdout = "KOTLIN_LOGGER_PROBE_STDOUT";
    private const string Stderr = "KOTLIN_LOGGER_PROBE_STDERR";
    private const string Warning = "KOTLIN_LOGGER_PROBE_WARNING";
    private const string Concurrent = "KOTLIN_LOGGER_PROBE_CONCURRENT_";

    private readonly object eventLock = new();
    private readonly List<string> events = new();

    public override void _LogMessage(string message, bool error)
    {
        string text = message.TrimEnd('\r', '\n');
        if (text == Stdout || text == Stderr)
            Record($"message|{text}|{Flag(error)}");
        else if (text.StartsWith(Concurrent, System.StringComparison.Ordinal))
            Record($"concurrent|{text}|{Flag(error)}|{Flag(GodotThread.IsMainThread())}");
    }

    public override void _LogError(
        string function, string file, int line, string code, string rationale,
        bool editorNotify, int errorType, Godot.Collections.Array<ScriptBacktrace> backtraces)
    {
        if (code != Warning)
            return;
        var frames = new List<string>();
        foreach (var trace in backtraces)
            frames.Add($"{trace.GetLanguageName()}={trace.GetFrameCount()}");
        Record($"error|{function}|{file}|{line}|{code}|{rationale}|{Flag(editorNotify)}|{errorType}|{string.Join(",", frames)}");
    }

    public string kotlin_logger_events()
    {
        lock (eventLock)
            return string.Join("\n", events);
    }

    private static string Flag(bool value) => value ? "true" : "false";

    private void Record(string entry)
    {
        lock (eventLock)
            events.Add(entry);
    }
}
