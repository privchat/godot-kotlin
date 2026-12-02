using Godot;
using Godot.Collections;
using System;
using System.Collections.Generic;

[Tool]
public partial class EditorCompanionImportReference : EditorImportPlugin
{
    private const string Parent = "res://manifest.r153manifest";
    private const string Child = "res://payload.r153payload";
    private const string Importer = "parity.companion.import";
    private readonly Stack<string> _sources = new();
    private readonly Stack<HashSet<string>> _dispatched = new();
    private long _childCalls;
    private bool _composed;
    private bool _refused;
    private bool _nestedCycle;

    public override string _GetImporterName() => Importer;
    public override string _GetVisibleName() => "Companion importer";
    public override string[] _GetRecognizedExtensions() => new[] { "r153manifest", "r153payload" };
    public override string _GetSaveExtension() => "res";
    public override string _GetResourceType() => "Resource";
    public override int _GetPresetCount() => 1;
    public override string _GetPresetName(int preset) => "Default";
    public override float _GetPriority() => 1;
    public override int _GetImportOrder() => 0;
    public override bool _CanImportThreaded() => false;
    public override Array<Dictionary> _GetImportOptions(string path, int preset) => new()
    {
        new Dictionary { ["name"] = "caption", ["default_value"] = new StringName("initial") },
        new Dictionary { ["name"] = "weight", ["default_value"] = 1.0 },
    };

    public override Error _Import(string path, string savePath, Dictionary options, Array<string> platforms, Array<string> files)
    {
        _sources.Push(path);
        _dispatched.Push(new HashSet<string>());
        try
        {
            string body = FileAccess.GetFileAsString(path).Trim();
            if (path == Child)
            {
                _childCalls++;
                using var name = options[new StringName("caption")].AsStringName();
                if (name.ToString() == "配套") _nestedCycle = Compose(Parent) == Error.CyclicLink;
                var weight = options[new StringName("weight")].AsDouble().ToString("0.0#", System.Globalization.CultureInfo.InvariantCulture);
                return Save($"{body}:{name}:{weight}", savePath);
            }
            if (body == "compose")
            {
                var metadataRow = new Godot.Collections.Dictionary<StringName, Variant>
                {
                    [new StringName("origin")] = new NodePath("Root/Payload"),
                    [new StringName("revision")] = 9_007_199_254_740_993L,
                };
                var metadata = new Godot.Collections.Dictionary<StringName, Variant> { [new StringName("source")] = metadataRow };
                var overrides = new Godot.Collections.Dictionary<StringName, Variant>
                {
                    [new StringName("caption")] = new StringName("配套"), [new StringName("weight")] = 2.5,
                };
                var result = Compose(Child, overrides, metadata);
                metadataRow.Clear();
                _composed = result == Error.Ok && Compose(Child) == Error.AlreadyInUse && _nestedCycle;
            }
            else if (body == "reject")
            {
                long before = _childCalls;
                var optionsWithNan = new Godot.Collections.Dictionary<StringName, Variant>
                {
                    [new StringName("caption")] = new StringName("unwritten"), [new StringName("weight")] = double.NaN,
                };
                var invalidOptions = Compose(Child, optionsWithNan);
                var validOptions = new Godot.Collections.Dictionary<StringName, Variant> { [new StringName("caption")] = new StringName("unwritten") };
                using var invalidResource = new Resource();
                using var invalidRow = new Godot.Collections.Array { 3, invalidResource };
                var invalidMetadata = new Godot.Collections.Dictionary<StringName, Variant> { [new StringName("source")] = invalidRow };
                _refused = invalidOptions == Error.InvalidData && Compose(Child, validOptions, invalidMetadata) == Error.InvalidData &&
                    Compose("res://./payload.r153payload") == Error.InvalidParameter &&
                    Compose("res://missing.r153payload") == Error.FileNotFound &&
                    Compose(Parent) == Error.CyclicLink && _childCalls == before;
            }
            return Save(body, savePath);
        }
        finally
        {
            _dispatched.Pop();
            _sources.Pop();
        }
    }

    private Error Compose(string path, Godot.Collections.Dictionary<StringName, Variant> overrides = null, Godot.Collections.Dictionary<StringName, Variant> metadata = null)
    {
        if (_sources.Count == 0 || OS.GetThreadCallerId() != OS.GetMainThreadId()) return Error.Unavailable;
        if (!path.StartsWith("res://", StringComparison.Ordinal) || path.Contains("/./", StringComparison.Ordinal))
            return Error.InvalidParameter;
        if (_sources.Contains(path)) return Error.CyclicLink;
        if (_dispatched.Peek().Contains(path)) return Error.AlreadyInUse;
        if (!FileAccess.FileExists(path)) return Error.FileNotFound;
        if (overrides != null && overrides.TryGetValue(new StringName("weight"), out var weight) && !double.IsFinite(weight.AsDouble()))
            return Error.InvalidData;
        if (metadata != null && metadata[new StringName("source")].VariantType == Variant.Type.Array) return Error.InvalidData;
        _dispatched.Peek().Add(path);
        using var empty = new Dictionary();
        return AppendImportExternalResource(path, overrides == null ? empty : (Dictionary)overrides, Importer,
            metadata == null ? default : Variant.From(metadata));
    }

    private static Error Save(string name, string path)
    {
        using var resource = new Resource { ResourceName = name };
        return ResourceSaver.Save(resource, path + ".res");
    }

    public long child_calls() => _childCalls;
    public bool composed() => _composed;
    public bool refused() => _refused;
    public bool outside_scope() => Compose(Child) == Error.Unavailable;
}
