using System.Linq;
using Godot;

[Tool]
public partial class EditorPlayReference : EditorPlugin
{
    private const string Scene = "res://editor_play_game.tscn";
    private const string Breakpoint = "res://editor_play_game.gd:12";
    private static readonly StringName Events = "editor_play_events";
    private static readonly StringName Mode = "editor_play_mode";
    private static readonly StringName PluginId = "editor_play_plugin_id";

    public override void _EnterTree()
    {
        Engine.Singleton.SetMeta(PluginId, GetInstanceId());
        Note("enter");
    }

    public override void _ExitTree() => Note("exit");
    public override void _EnablePlugin() => Note("enable");
    public override void _DisablePlugin() => Note("disable");

    public override bool _Build()
    {
        var mode = Engine.Singleton.GetMeta(Mode, "block").AsString();
        Note("build:" + mode);
        return mode == "run";
    }

    public override string[] _RunScene(string scene, string[] args)
    {
        var target = scene == Scene && args.Contains("--headless");
        Note(target ? "args:true" : "args:false");
        return target ? args.Concat(new[] { "--", "from-editor-plugin" }).ToArray() : args;
    }

    public override string[] _GetBreakpoints()
    {
        Note("breakpoints");
        return new[] { Breakpoint };
    }

    private static void Note(string value)
    {
        var engine = Engine.Singleton;
        engine.SetMeta(Events, engine.GetMeta(Events, "").AsString() + value + ";");
    }
}
