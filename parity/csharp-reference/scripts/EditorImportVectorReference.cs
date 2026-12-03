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
    };

    public override bool _GetOptionVisibility(string path, StringName option, Dictionary options) =>
        ValidExtent(options, out _) && options.TryGetValue(new StringName("enabled"), out var flag) && flag.AsBool();

    public override Error _Import(string path, string savePath, Dictionary options, Array<string> platforms, Array<string> generated)
    {
        if (!ValidExtent(options, out var size))
            return Error.InvalidData;
        _imports++;
        _shape = $"{size.X},{size.Y}";
        if (size.X < 1 || size.X > 7 || size.Y < 1 || size.Y > 7)
            return Error.InvalidData;
        using var atlas = Image.CreateEmpty(8, 8, false, Image.Format.Rgba8);
        atlas.Fill(Colors.Red);
        atlas.SetPixel(size.X - 1, size.Y - 1, Colors.Magenta);
        using var crop = atlas.GetRegion(new Rect2I(Vector2I.Zero, size));
        return ResourceSaver.Save(crop, savePath + ".res");
    }

    public long import_calls() => _imports;
    public string last_shape() => _shape;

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
