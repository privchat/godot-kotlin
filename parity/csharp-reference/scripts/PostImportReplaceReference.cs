using Godot;

[Tool]
public partial class PostImportReplaceReference : EditorScenePostImport
{
    public override GodotObject _PostImport(Node scene)
    {
        string source = GetSourceFile();
        string name = source.GetFile().GetBaseName();
        Note("source_id", scene.GetInstanceId());
        Note("source_file", source);
        if (name == "unchanged")
            return scene;

        Node copy = scene.Duplicate();
        Note("copy_id", copy.GetInstanceId());
        var marker = new Node3D { Name = "Replacement_" + name };
        copy.AddChild(marker);
        marker.Owner = copy;
        if (name == "declined")
        {
            copy.Free();
            return scene;
        }

        scene.Free();
        return copy;
    }

    private static void Note(string key, Variant value) => Engine.Singleton.SetMeta("postreplacement_" + key, value);
}
