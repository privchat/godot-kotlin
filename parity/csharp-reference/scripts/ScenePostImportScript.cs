using Godot;

[Tool]
public partial class ScenePostImportScript : EditorScenePostImport
{
    public override GodotObject _PostImport(Node scene)
    {
        if (scene == null) return null;
        ScenePostImportWitness.ImportedScripts.Add(GetInstanceId());
        string source = GetSourceFile();
        var child = new Node3D { Name = "Script_" + source.GetFile().GetBaseName() };
        scene.AddChild(child);
        child.Owner = scene;
        PostImportLog.Note($"postscript:{source} root={scene.Name}");
        return scene;
    }
}
