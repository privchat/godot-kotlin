using Godot;

[Tool, GlobalClass]
public partial class KotlinEditorScriptProbe : EditorScript
{
    public override void _Run()
    {
        var editor = GetEditorInterface();
        var scene = GetScene();
        if (editor != EditorInterface.Singleton || scene != editor.GetEditedSceneRoot())
            throw new System.InvalidOperationException("EditorScript received a stale scene");
        if (scene != null)
        {
            var child = new Node3D { Name = "FromKotlinEditorScript" };
            scene.AddChild(child);
            child.Owner = scene;
        }
        var log = System.Environment.GetEnvironmentVariable("GODOT_KOTLIN_PIPELINE_LOG");
        System.IO.File.AppendAllText(log, $"es:run scene={scene?.Name.ToString() ?? "none"}\n");
    }
}
