using Godot;

[Tool]
public partial class EditorMainScreenReference : EditorPlugin
{
    private static readonly StringName Events = "kotlin_main_events";
    private Label _screen;

    public override void _EnterTree()
    {
        Note("enter");
        _screen = new Label
        {
            Name = "KotlinMainScreen",
            Text = "Kotlin main screen",
            Visible = false,
        };
        EditorInterface.Singleton.GetEditorMainScreen().AddChild(_screen);
        MainScreenChanged += name => Note("screen:" + name);
    }

    public override void _ExitTree()
    {
        _screen?.Free();
        _screen = null;
        Note("exit");
    }

    public override void _EnablePlugin() => Note("enable");
    public override void _DisablePlugin() => Note("disable");
    public override bool _HasMainScreen() => true;
    public override string _GetPluginName() => "KotlinMain";

    public override Texture2D _GetPluginIcon()
    {
        Note("icon");
        return EditorInterface.Singleton.GetBaseControl().GetThemeIcon("Node", "EditorIcons");
    }

    public override void _MakeVisible(bool visible)
    {
        if (_screen != null)
            _screen.Visible = visible;
        Note(visible ? "visible:true" : "visible:false");
    }

    private static void Note(string value)
    {
        var engine = Engine.Singleton;
        string before = engine.GetMeta(Events, "").AsString();
        engine.SetMeta(Events, before.Length == 0 ? value : before + ";" + value);
    }
}
