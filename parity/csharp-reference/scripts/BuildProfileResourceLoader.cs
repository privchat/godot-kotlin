using Godot;

[Tool]
public partial class BuildProfileResourceLoader : ResourceFormatLoader
{
    public override string[] _GetRecognizedExtensions() => new[] { "kres" };

    public override bool _RecognizePath(string path, StringName type) =>
        path == "res://profile_class_witness.kres";

    public override string _GetResourceType(string path) =>
        path == "res://profile_class_witness.kres" ? "Resource" : "";

    public override string[] _GetClassesUsed(string path) =>
        path == "res://profile_class_witness.kres" ? new[] { "Gradient", "Curve" } : System.Array.Empty<string>();
}
