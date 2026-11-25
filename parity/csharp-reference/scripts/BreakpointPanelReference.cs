using Godot;

[Tool]
public partial class BreakpointPanelReference : EditorDebuggerPlugin
{
    private const string Trace = "publication_breakpoint_events";

    public override void _GotoScriptLine(Script script, int line) =>
        Record($"goto:{script.ResourcePath}:{line};");

    public override void _BreakpointSetInTree(Script script, int line, bool enabled) =>
        Record($"set:{script.ResourcePath}:{line}:{(enabled ? "true" : "false")};");

    public override void _BreakpointsClearedInTree() => Record("clear;");

    public void dispose_reference() => Dispose();

    private static void Record(string value)
    {
        var engine = Engine.Singleton;
        engine.SetMeta(Trace, engine.GetMeta(Trace, "").AsString() + value);
    }
}
