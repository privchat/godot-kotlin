using Godot;

[Tool]
public partial class LoaderPackingReference : ResourceFormatLoader
{
    private const string Owner = "res://dependency_owner.kres";

    public override bool _HandlesType(StringName type) => type == "Resource";

    public override bool _RecognizePath(string path, StringName type) => path == Owner;

    public override string[] _GetRecognizedExtensions() => new[] { "kres" };

    public override string[] _GetDependencies(string path, bool addTypes) =>
        path == Owner ? new[] { FileAccess.GetFileAsString(path) } : System.Array.Empty<string>();
}
