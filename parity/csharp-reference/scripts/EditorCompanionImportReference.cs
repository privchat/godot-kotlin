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
    public override Array<Dictionary> _GetImportOptions(string path, int preset)
    {
        var rows = new Array<Dictionary>
        {
        new Dictionary { ["name"] = "caption", ["default_value"] = new StringName("initial") },
        new Dictionary { ["name"] = "weight", ["default_value"] = 1.0 },
        };
        foreach (var option in MathOptions(false))
            rows.Add(new Dictionary { ["name"] = option.Key.ToString(), ["default_value"] = option.Value });
        return rows;
    }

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
                var edited = name.ToString() == "配套";
                foreach (var option in MathOptions(edited))
                    if (!options.TryGetValue(option.Key, out var value) || value.VariantType != option.Value.VariantType ||
                        !SameMath(value, option.Value))
                        return Error.InvalidData;
                if (edited) _nestedCycle = Compose(Parent) == Error.CyclicLink;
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
                foreach (var option in MathOptions(true)) overrides[option.Key] = option.Value;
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
                var optionsWithInfiniteMath = new Godot.Collections.Dictionary<StringName, Variant>
                {
                    [new StringName("caption")] = new StringName("unwritten"),
                    [new StringName("offset")] = new Vector2(float.PositiveInfinity, 0.5f),
                };
                var invalidMath = Compose(Child, optionsWithInfiniteMath);
                var validOptions = new Godot.Collections.Dictionary<StringName, Variant> { [new StringName("caption")] = new StringName("unwritten") };
                using var invalidResource = new Resource();
                using var invalidRow = new Godot.Collections.Array { 3, invalidResource };
                var invalidMetadata = new Godot.Collections.Dictionary<StringName, Variant> { [new StringName("source")] = invalidRow };
                _refused = invalidOptions == Error.InvalidData && invalidMath == Error.InvalidData && Compose(Child, validOptions, invalidMetadata) == Error.InvalidData &&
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
        if (overrides != null && overrides.TryGetValue(new StringName("offset"), out var offset) &&
            offset.VariantType == Variant.Type.Vector2 && !float.IsFinite(offset.AsVector2().X))
            return Error.InvalidData;
        if (metadata != null && metadata[new StringName("source")].VariantType == Variant.Type.Array) return Error.InvalidData;
        _dispatched.Peek().Add(path);
        using var empty = new Dictionary();
        return AppendImportExternalResource(path, overrides == null ? empty : (Dictionary)overrides, Importer,
            metadata == null ? default : Variant.From(metadata));
    }

    private static bool SameMath(Variant actual, Variant expected) => expected.VariantType switch
    {
        Variant.Type.Vector2 => actual.AsVector2() == expected.AsVector2(),
        Variant.Type.Vector2I => actual.AsVector2I() == expected.AsVector2I(),
        Variant.Type.Vector3 => actual.AsVector3() == expected.AsVector3(),
        Variant.Type.Vector3I => actual.AsVector3I() == expected.AsVector3I(),
        Variant.Type.Rect2I => actual.AsRect2I() == expected.AsRect2I(),
        Variant.Type.Color => actual.AsColor() == expected.AsColor(),
        _ => false,
    };

    private static Godot.Collections.Dictionary<StringName, Variant> MathOptions(bool edited) => new()
    {
        [new StringName("offset")] = edited ? new Vector2(-0.75f, 0.5f) : new Vector2(0.25f, -0.5f),
        [new StringName("extent")] = edited ? new Vector2I(4, 7) : new Vector2I(2, 3),
        [new StringName("direction")] = edited ? new Vector3(0.5f, -0.25f, -1) : new Vector3(-1, 0.5f, 0.25f),
        [new StringName("anchor")] = edited ? new Vector3I(int.MaxValue, 1, int.MinValue) : new Vector3I(int.MinValue, 0, int.MaxValue),
        [new StringName("region")] = edited ? new Rect2I(-1, 6, 2, 3) : new Rect2I(1, 2, 3, 4),
        [new StringName("tint")] = edited ? Colors.Lime : Colors.Red,
    };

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
