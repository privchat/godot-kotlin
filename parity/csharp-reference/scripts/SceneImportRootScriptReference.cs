using Godot;
using Godot.Collections;
using System.Collections.Generic;

[Tool]
public partial class SceneImportRootScriptReference : EditorSceneFormatImporter
{
    private readonly List<string> _received = new();

    public override string[] _GetExtensions() => new[] { "r180scene" };

    public override GodotObject _ImportScene(string path, uint flags, Dictionary options)
    {
        using var option = new StringName("nodes/root_script");
        _received.Add(options.TryGetValue(option, out var value) && value.VariantType == Variant.Type.Object
            && value.AsGodotObject() is Script script
            ? script.ResourcePath : "");
        return new Node3D { Name = "ImportedRoot" };
    }

    public long import_calls() => _received.Count;
    public string script_snapshot(int index) => index >= 0 && index < _received.Count
        ? _received[index] : "<missing>";
}
