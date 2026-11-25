using Godot;
using Godot.Collections;

[Tool]
public partial class EditorSceneStateReference : EditorPlugin
{
    private static readonly StringName PluginId = "scene_state_plugin_id";
    private static readonly StringName DraftScene = "scene_state_draft_scene";
    private static readonly StringName DraftValue = "scene_state_draft_value";
    private static readonly StringName Restored = "scene_state_restored";
    private static readonly StringName Events = "scene_state_events";
    private static readonly StringName SavedProperty = "authored_revision";
    private readonly System.Collections.Generic.Dictionary<string, string> revisions = new();

    public override void _EnterTree()
    {
        Engine.Singleton.SetMeta(PluginId, GetInstanceId());
        Note("enter");
    }

    public override void _ExitTree() => Note("exit");
    public override void _EnablePlugin() => Note("enable");
    public override void _DisablePlugin() => Note("disable");
    public override string _GetPluginName() => "SceneStateParity";

    public override void _ApplyChanges()
    {
        var root = EditorInterface.Singleton.GetEditedSceneRoot();
        var engine = Engine.Singleton;
        var draft = engine.GetMeta(DraftValue, "").AsString();
        if (root == null || draft.Length == 0 || root.SceneFilePath != engine.GetMeta(DraftScene, "").AsString())
            return;
        engine.SetMeta(DraftValue, "");
        revisions[root.SceneFilePath] = draft;
        root.SetMeta(SavedProperty, draft);
        Note("apply:" + draft);
    }

    public override Dictionary _GetState()
    {
        var root = EditorInterface.Singleton.GetEditedSceneRoot();
        if (root == null || !revisions.TryGetValue(root.SceneFilePath, out var revision))
            return new Dictionary();
        Note("capture:" + revision);
        return new Dictionary { ["revision"] = revision };
    }

    public override void _SetState(Dictionary state)
    {
        var root = EditorInterface.Singleton.GetEditedSceneRoot();
        if (root == null || !state.TryGetValue("revision", out var value)
            || value.VariantType != Variant.Type.String || value.AsString().Length == 0)
            return;
        var revision = value.AsString();
        revisions[root.SceneFilePath] = revision;
        Engine.Singleton.SetMeta(Restored, revision);
        Note("restore:" + revision);
    }

    public override void _Clear()
    {
        revisions.Clear();
        Note("clear");
    }

    private static void Note(string value)
    {
        var engine = Engine.Singleton;
        engine.SetMeta(Events, engine.GetMeta(Events, "").AsString() + value + ";");
    }
}
