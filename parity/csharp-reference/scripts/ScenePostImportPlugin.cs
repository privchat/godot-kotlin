using Godot;

[Tool]
public partial class ScenePostImportPlugin : EditorScenePostImportPlugin
{
    private int _nodesSeen;
    private string Marker() => GetOptionValue("kotlin/marker").AsString();
    public override void _GetImportOptions(string path)
    {
        AddImportOption("kotlin/marker", "post");
        PostImportLog.Note($"post:options:{path.GetFile()}");
    }
    public override void _PreProcess(Node scene)
    {
        _nodesSeen = 0;
        PostImportLog.Note($"post:pre:{scene?.Name} marker={Marker()}");
    }
    public override void _InternalProcess(int category, Node baseNode, Node node, Resource resource)
    {
        if (category == 0) _nodesSeen++;
    }
    public override void _PostProcess(Node scene)
    {
        if (scene == null) return;
        string marker = Marker();
        var child = new Node3D { Name = "Kotlin_" + marker };
        scene.AddChild(child);
        child.Owner = scene;
        PostImportLog.Note($"post:post:{scene.Name} marker={marker} nodes={_nodesSeen}");
    }
}

internal static class PostImportLog
{
    internal static void Note(string text)
    {
        string path = OS.GetEnvironment("GODOT_KOTLIN_PIPELINE_LOG");
        if (path.Length > 0) System.IO.File.AppendAllText(path, text + "\n");
    }
}
