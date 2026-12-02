using Godot;

[Tool]
public partial class DebuggerPayloadHostReference : EditorPlugin
{
    private DebuggerPayloadReference _plugin;

    public override void _EnterTree()
    {
        _plugin = new DebuggerPayloadReference();
        AddDebuggerPlugin(_plugin);
        Engine.Singleton.SetMeta("debugsnap_plugin", _plugin.GetInstanceId());
    }

    public override void _ExitTree()
    {
        if (_plugin is null)
            return;
        RemoveDebuggerPlugin(_plugin);
        _plugin.Dispose();
        _plugin = null;
    }
}
