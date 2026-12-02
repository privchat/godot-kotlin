using Godot;
using Godot.Collections;

[Tool]
public partial class DependencyRenameLoader : ResourceFormatLoader
{
    private const string Owner = "res://dependency_owner.kres";
    private int _renames;
    private Error? _renameResult;

    public void kotlin_set_dependency_rename_result(long result) => _renameResult = (Error)result;

    public override string[] _GetRecognizedExtensions() => new[] { "kres" };
    public override bool _RecognizePath(string path, StringName type) => path == Owner;
    public override string _GetResourceType(string path) => path == Owner ? "Resource" : "";

    public override string[] _GetDependencies(string path, bool addTypes)
    {
        string dependency = path == Owner ? FileAccess.GetFileAsString(path) : "";
        return dependency.Length == 0 ? System.Array.Empty<string>() : new[] { dependency };
    }

    public override Error _RenameDependencies(string path, Dictionary remaps)
    {
        if (path != Owner)
            return Error.Unavailable;
        if (_renameResult is Error result)
            return result;
        var before = FileAccess.GetFileAsString(path);
        if (!remaps.TryGetValue(before, out var after))
            return Error.Ok;

        using var file = FileAccess.Open(path, FileAccess.ModeFlags.Write);
        if (file == null)
            return Error.CantOpen;
        if (!file.StoreString(after.AsString()))
            return Error.FileCantWrite;
        file.Close();
        _renames++;
        return Error.Ok;
    }

    public int kotlin_dependency_renames() => _renames;
}
