using Godot;

[Tool]
public partial class EditorLayoutReference : EditorPlugin
{
    private static readonly StringName PluginId = "layout_plugin_id";
    private static readonly StringName Draft = "layout_draft";
    private static readonly StringName Captured = "layout_captured";
    private static readonly StringName Restored = "layout_restored";
    private static readonly StringName PositionKey = "layout_position";
    private static readonly StringName Rejected = "layout_rejected";
    private const string Section = "GodotKotlinLayoutParity";

    public override void _EnterTree() => Engine.Singleton.SetMeta(PluginId, GetInstanceId());

    public override void _GetWindowLayout(ConfigFile configuration)
    {
        var engine = Engine.Singleton;
        var revision = engine.GetMeta(Draft, "").AsString();
        if (revision.Length == 0)
            return;
        configuration.SetValue(Section, "revision", revision);
        configuration.SetValue(Section, "position", new Vector2I(-12, 27));
        engine.SetMeta(Captured, revision);
    }

    public override void _SetWindowLayout(ConfigFile configuration)
    {
        if (!configuration.HasSectionKey(Section, "revision"))
            return;
        var revision = configuration.GetValue(Section, "revision", "");
        var position = configuration.GetValue(Section, "position", default);
        var engine = Engine.Singleton;
        if (revision.VariantType != Variant.Type.String || revision.AsString().Length == 0
            || position.VariantType != Variant.Type.Vector2I)
        {
            engine.SetMeta(Rejected, true);
            return;
        }
        engine.SetMeta(Restored, revision);
        engine.SetMeta(PositionKey, position);
    }
}
