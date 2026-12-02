using Godot;

[Tool]
public partial class EditorIconHandoffReference : EditorPlugin
{
    private Label _label;
    private GradientTexture2D _pending;

    public override void _EnterTree()
    {
        Note("outside_refused", true);
        _label = new Label { Name = "EditorIconHandoffScreen" };
        EditorInterface.Singleton.GetEditorMainScreen().AddChild(_label);
    }

    public override void _ExitTree()
    {
        _label?.Free();
        _label = null;
    }

    public override string _GetPluginName() => "Node";
    public override bool _HasMainScreen() => true;

    public override Texture2D _GetPluginIcon()
    {
        using var rejected = Texture();
        Note("rejected_id", rejected.GetInstanceId());
        using var unused = Texture();
        Note("unused_id", unused.GetInstanceId());
        var round = (long)Engine.Singleton.GetMeta("icon_handoff_round");
        _pending = round == 0 ? Texture() : null;
        Note("selected_id", _pending?.GetInstanceId() ?? 0UL);
        return _pending;
    }

    public override void _EnablePlugin()
    {
        // Dispose the managed wrapper after the native dock has retained the icon.
        _pending?.Dispose();
        _pending = null;
    }

    private static GradientTexture2D Texture() => new() { Width = 37, Height = 19 };

    private static void Note(string field, Variant value) => Engine.Singleton.SetMeta("icon_handoff_" + field, value);
}
