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
    private readonly System.Collections.Generic.Dictionary<string, string> externalDrafts = new();
    private string reportedDraft;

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
        externalDrafts[root.SceneFilePath] = draft;
        root.SetMeta(SavedProperty, draft);
        Note("apply:" + draft);
    }

    public override string _GetUnsavedStatus(string forScene)
    {
        if (!externalDrafts.TryGetValue(forScene, out var draft))
            return "";
        if (reportedDraft != draft)
        {
            reportedDraft = draft;
            Note("external-unsaved:" + draft);
        }
        return "External data pending for " + forScene;
    }

    public override void _SaveExternalData()
    {
        var root = EditorInterface.Singleton.GetEditedSceneRoot();
        if (root == null || !externalDrafts.TryGetValue(root.SceneFilePath, out var draft))
            return;

        using var file = FileAccess.Open(root.SceneFilePath + ".authoring.txt", FileAccess.ModeFlags.Write);
        if (file == null)
        {
            Note("external-open-failed:" + draft);
            return;
        }
        var stored = file.StoreString(draft);
        file.Close();
        if (!stored)
        {
            Note("external-store-failed:" + draft);
            return;
        }
        externalDrafts.Remove(root.SceneFilePath);
        reportedDraft = null;
        Note("external-saved:" + draft);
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
        externalDrafts.Clear();
        reportedDraft = null;
        Note("clear");
    }

    private static void Note(string value)
    {
        var engine = Engine.Singleton;
        engine.SetMeta(Events, engine.GetMeta(Events, "").AsString() + value + ";");
    }
}
