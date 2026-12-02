using Godot;
using System.IO;

[Tool]
public partial class ExportCopyHandoffReference : EditorExportPlugin
{
    private Resource _lastCopy;
    private long _resources;
    private long _scenes;
    private ulong _declinedResource;
    private ulong _oldScene;
    private ulong _declinedScene;
    private ulong _replacement;

    private static void Note(string message) => File.AppendAllText(
        OS.GetEnvironment("GODOT_KOTLIN_PIPELINE_LOG"), "handoff:" + message + "\n");

    public override string _GetName() => "Export copy handoff";
    public override ulong _GetCustomizationConfigurationHash() => 157;
    public override bool _BeginCustomizeResources(EditorExportPlatform platform, string[] features) => true;
    public override bool _BeginCustomizeScenes(EditorExportPlatform platform, string[] features) => true;

    public override Resource _CustomizeResource(Resource source, string path)
    {
        string name = source.ResourceName;
        if (name is not ("AuthorDirect" or "AuthorNested" or "AuthorDeclined")) return null;
        _lastCopy?.Dispose();
        _lastCopy = null;
        _resources++;
        var copy = source.Duplicate(true);
        copy.ResourceName = name.Replace("Author", "Export");
        if (name == "AuthorDeclined")
        {
            _declinedResource = copy.GetInstanceId();
            copy.Dispose();
            return null;
        }
        _lastCopy = copy;
        return copy;
    }

    public override Node _CustomizeScene(Node source, string path)
    {
        if (path is not ("res://customization/accepted.tscn" or "res://customization/declined.tscn")) return null;
        _scenes++;
        var copy = source.Duplicate();
        if (path.EndsWith("accepted.tscn"))
        {
            _oldScene = source.GetInstanceId();
            _replacement = copy.GetInstanceId();
            copy.Name = "ExportRoot";
            copy.SetMeta("state", "ExportScene");
            copy.GetChild(0).Name = "ExportChild";
            source.Free();
            return copy;
        }
        _declinedScene = copy.GetInstanceId();
        copy.Name = "Discarded";
        copy.Free();
        return null;
    }

    public override void _EndCustomizeResources()
    {
        _lastCopy?.Dispose();
        _lastCopy = null;
        var released = _declinedResource == 0 || !IsInstanceIdValid(_declinedResource);
        Note($"resources={_resources} declined={released.ToString().ToLowerInvariant()} immediate=managed");
    }

    public override void _EndCustomizeScenes()
    {
        var retired = _scenes == 0 || (_replacement != 0 && _oldScene != 0 && _declinedScene != 0 &&
            !IsInstanceIdValid(_oldScene) && !IsInstanceIdValid(_declinedScene));
        Note($"scenes={_scenes} retired={retired.ToString().ToLowerInvariant()}");
    }
}
