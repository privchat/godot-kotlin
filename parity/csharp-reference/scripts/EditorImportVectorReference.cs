using Godot;
using Godot.Collections;

[Tool]
public partial class EditorImportVectorReference : EditorImportPlugin
{
    private long _imports;
    private string _shape = "none";

    public override string _GetImporterName() => "parity.crop.extent";
    public override string _GetVisibleName() => "Crop extent";
    public override string[] _GetRecognizedExtensions() => new[] { "r190crop" };
    public override string _GetSaveExtension() => "res";
    public override string _GetResourceType() => "Image";
    public override float _GetPriority() => 1;
    public override int _GetImportOrder() => 0;
    public override int _GetPresetCount() => 1;
    public override string _GetPresetName(int index) => "Default";
    public override bool _CanImportThreaded() => false;

    public override Array<Dictionary> _GetImportOptions(string path, int preset) => new()
    {
        new Dictionary { ["name"] = "enabled", ["default_value"] = true },
        new Dictionary { ["name"] = "crop_extent", ["default_value"] = new Vector2I(2, 3) },
        new Dictionary { ["name"] = "offset", ["default_value"] = new Vector2(0.25f, -0.5f) },
        new Dictionary { ["name"] = "direction", ["default_value"] = new Vector3(-1, 0.5f, 0.25f) },
        new Dictionary { ["name"] = "anchor", ["default_value"] = new Vector3I(int.MinValue, 0, int.MaxValue) },
        new Dictionary { ["name"] = "region", ["default_value"] = new Rect2I(1, 2, 3, 4) },
        new Dictionary { ["name"] = "tint", ["default_value"] = Colors.Red },
    };

    public override bool _GetOptionVisibility(string path, StringName option, Dictionary options) =>
        ValidExtent(options, out _) && ValidMath(options, out _) && options.TryGetValue(new StringName("enabled"), out var flag) && flag.AsBool();

    public override Error _Import(string path, string savePath, Dictionary options, Array<string> platforms, Array<string> generated)
    {
        if (!ValidExtent(options, out var size) || !ValidMath(options, out var tint))
            return Error.InvalidData;
        _imports++;
        _shape = $"{size.X},{size.Y}";
        if (size.X < 1 || size.X > 7 || size.Y < 1 || size.Y > 7)
            return Error.InvalidData;
        using var atlas = Image.CreateEmpty(8, 8, false, Image.Format.Rgba8);
        atlas.Fill(tint);
        atlas.SetPixel(size.X - 1, size.Y - 1, Colors.Magenta);
        using var crop = atlas.GetRegion(new Rect2I(Vector2I.Zero, size));
        return ResourceSaver.Save(crop, savePath + ".res");
    }

    public long import_calls() => _imports;
    public string last_shape() => _shape;

    private static bool TryOption(Dictionary options, string name, Variant.Type type, out Variant value)
    {
        using var key = new StringName(name);
        return options.TryGetValue(key, out value) && value.VariantType == type;
    }

    private static bool ValidMath(Dictionary options, out Color tint)
    {
        tint = default;
        if (!TryOption(options, "offset", Variant.Type.Vector2, out var offsetValue) ||
            !TryOption(options, "direction", Variant.Type.Vector3, out var directionValue) ||
            !TryOption(options, "anchor", Variant.Type.Vector3I, out var anchorValue) ||
            !TryOption(options, "region", Variant.Type.Rect2I, out var regionValue) ||
            !TryOption(options, "tint", Variant.Type.Color, out var tintValue))
            return false;
        var offset = offsetValue.AsVector2();
        var direction = directionValue.AsVector3();
        var anchor = anchorValue.AsVector3I();
        var region = regionValue.AsRect2I();
        tint = tintValue.AsColor();
        return (offset == new Vector2(0.25f, -0.5f) && direction == new Vector3(-1, 0.5f, 0.25f) &&
                anchor == new Vector3I(int.MinValue, 0, int.MaxValue) && region == new Rect2I(1, 2, 3, 4) && tint == Colors.Red) ||
               (offset == new Vector2(-0.75f, 0.5f) && direction == new Vector3(0.5f, -0.25f, -1) &&
                anchor == new Vector3I(int.MaxValue, 1, int.MinValue) && region == new Rect2I(-1, 6, 2, 3) && tint == Colors.Lime);
    }

    private static bool ValidExtent(Dictionary options, out Vector2I size)
    {
        size = default;
        using var key = new StringName("crop_extent");
        if (!options.TryGetValue(key, out var value) || value.VariantType != Variant.Type.Vector2I)
            return false;
        size = value.AsVector2I();
        return true;
    }
}
