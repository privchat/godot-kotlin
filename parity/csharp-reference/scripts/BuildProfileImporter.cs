using Godot;

[Tool]
public partial class BuildProfileImporter : TextImporter
{
    public override string[] _GetBuildDependencies(string path) =>
        path == "res://profile_import_witness.kimp"
            ? new[] { "res://profile_dependency.tres" }
            : System.Array.Empty<string>();
}
