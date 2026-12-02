using Godot;
using Godot.Collections;
using System.Collections.Generic;

[Tool]
public partial class TypedEditorImportReference : EditorImportPlugin
{
    private long _imports;
    private long _visible;
    private long _hidden;
    private bool _main = true;
    private Dictionary _first;

    public override string _GetImporterName() => "parity.typed.editor.import";
    public override string _GetVisibleName() => "Typed import options";
    public override string[] _GetRecognizedExtensions() => new[] { "r144schema" };
    public override string _GetSaveExtension() => "res";
    public override string _GetResourceType() => "Resource";
    public override float _GetPriority() => 1;
    public override int _GetImportOrder() => 0;
    public override int _GetFormatVersion() => 3;
    public override int _GetPresetCount() => 2;
    public override string _GetPresetName(int index) => index == 1 ? "Upper output" : "Plain output";
    public override bool _CanImportThreaded() => false;

    private static Dictionary Option(string name, Variant value, PropertyHint hint = PropertyHint.None, string hintString = "") =>
        new() { ["name"] = name, ["default_value"] = value, ["property_hint"] = (int)hint,
                ["hint_string"] = hintString, ["usage"] = (int)PropertyUsageFlags.Default };

    private static Array<Dictionary> Validate(Array<Dictionary> options)
    {
        var names = new HashSet<string>();
        foreach (var option in options)
            if (!option.ContainsKey("name") || !option.ContainsKey("default_value") ||
                !names.Add(option["name"].AsString()))
                return new();
        return options;
    }

    public override Array<Dictionary> _GetImportOptions(string path, int preset)
    {
        if (path.EndsWith("malformed.r144schema"))
            return Validate(new() { Option("enabled", true), Option("enabled", false) });
        return Validate(new()
        {
            Option("enabled", true), Option("mode", preset, PropertyHint.Enum, "Plain,Upper"),
            Option("basis", new StringName("导入")), Option("weight", 1.25, PropertyHint.Range, "0,2,0.25"),
            Option("suffix", "!"),
        });
    }

    private static bool ValidValues(Dictionary options)
    {
        foreach (var (key, value) in options)
        {
            if (key.VariantType != Variant.Type.StringName || value.VariantType is not
                (Variant.Type.Int or Variant.Type.Bool or Variant.Type.Float or Variant.Type.String or Variant.Type.StringName))
                return false;
            if (value.VariantType == Variant.Type.Float && !double.IsFinite(value.AsDouble()))
                return false;
        }
        return true;
    }

    private static bool Has(Dictionary options, string name, Variant.Type type) =>
        options.TryGetValue(new StringName(name), out var value) && value.VariantType == type;

    public override bool _GetOptionVisibility(string path, StringName option, Dictionary options)
    {
        if (!ValidValues(options))
            return false;
        if (option.ToString() != "suffix")
            return true;
        var visible = Has(options, "enabled", Variant.Type.Bool) && options[new StringName("enabled")].AsBool()
            && Has(options, "basis", Variant.Type.StringName);
        if (visible) _visible++; else _hidden++;
        return visible;
    }

    public override Error _Import(string path, string savePath, Dictionary options, Array<string> platforms, Array<string> files)
    {
        if (!ValidValues(options))
            return Error.InvalidData;
        _imports++;
        _main &= OS.GetThreadCallerId() == OS.GetMainThreadId();
        if (path.EndsWith("malformed.r144schema"))
            return options.Count == 0 ? Save("empty-schema", savePath) : Error.InvalidData;
        if (!Has(options, "enabled", Variant.Type.Bool) || !Has(options, "mode", Variant.Type.Int)
            || !Has(options, "basis", Variant.Type.StringName) || !Has(options, "weight", Variant.Type.Float)
            || !Has(options, "suffix", Variant.Type.String))
            return Error.InvalidData;
        _first ??= options.Duplicate();
        var content = FileAccess.GetFileAsString(path).Trim();
        var result = options[new StringName("mode")].AsInt64() == 1 ? content.ToUpperInvariant() : content;
        var suffix = options[new StringName("enabled")].AsBool() ? options[new StringName("suffix")].AsString() : "";
        var basis = options[new StringName("basis")].AsStringName().ToString();
        var weight = options[new StringName("weight")].AsDouble().ToString(System.Globalization.CultureInfo.InvariantCulture);
        return Save($"{basis}:{result}:{suffix}:{weight}", savePath);
    }

    private static Error Save(string name, string path)
    {
        using var resource = new Resource { ResourceName = name };
        return ResourceSaver.Save(resource, path + ".res");
    }

    public long import_calls() => _imports;
    public long visibility_calls() => _visible;
    public long hidden_calls() => _hidden;
    public bool declaration_detached() => _first != null
        && _first[new StringName("basis")].AsStringName().ToString() == "导入"
        && _first[new StringName("mode")].AsInt64() == 0;
    public bool main_thread() => _main;
}
