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

    public override Array<Dictionary> _GetImportOptions(string path, int preset)
    {
        var rows = new Array<Dictionary>
        {
        new Dictionary { ["name"] = "enabled", ["default_value"] = true },
        new Dictionary { ["name"] = "crop_extent", ["default_value"] = new Vector2I(2, 3) },
        new Dictionary { ["name"] = "offset", ["default_value"] = new Vector2(0.25f, -0.5f) },
        new Dictionary { ["name"] = "direction", ["default_value"] = new Vector3(-1, 0.5f, 0.25f) },
        new Dictionary { ["name"] = "anchor", ["default_value"] = new Vector3I(int.MinValue, 0, int.MaxValue) },
        new Dictionary { ["name"] = "region", ["default_value"] = new Rect2I(1, 2, 3, 4) },
        new Dictionary { ["name"] = "tint", ["default_value"] = Colors.Red },
        };
        foreach (var (key, value) in AdditionalMath(false))
            rows.Add(new Dictionary { ["name"] = key, ["default_value"] = value });
        return rows;
    }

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
                anchor == new Vector3I(int.MinValue, 0, int.MaxValue) && region == new Rect2I(1, 2, 3, 4) && tint == Colors.Red && MatchesAdditionalMath(options, false)) ||
               (offset == new Vector2(-0.75f, 0.5f) && direction == new Vector3(0.5f, -0.25f, -1) &&
                anchor == new Vector3I(int.MaxValue, 1, int.MinValue) && region == new Rect2I(-1, 6, 2, 3) && tint == Colors.Lime && MatchesAdditionalMath(options, true));
    }

    private static bool MatchesAdditionalMath(Dictionary options, bool edited)
    {
        foreach (var (key, expected) in AdditionalMath(edited))
        {
            if (!TryOption(options, key, expected.VariantType, out var actual))
                return false;
            var same = expected.VariantType switch
            {
                Variant.Type.Rect2 => actual.AsRect2().Equals(expected.AsRect2()),
                Variant.Type.Vector4 => actual.AsVector4().Equals(expected.AsVector4()),
                Variant.Type.Vector4I => actual.AsVector4I().Equals(expected.AsVector4I()),
                Variant.Type.Quaternion => actual.AsQuaternion().Equals(expected.AsQuaternion()),
                Variant.Type.Plane => actual.AsPlane().Equals(expected.AsPlane()),
                Variant.Type.Aabb => actual.AsAabb().Equals(expected.AsAabb()),
                Variant.Type.Transform2D => actual.AsTransform2D().Equals(expected.AsTransform2D()),
                Variant.Type.Basis => actual.AsBasis().Equals(expected.AsBasis()),
                Variant.Type.Transform3D => actual.AsTransform3D().Equals(expected.AsTransform3D()),
                Variant.Type.Projection => actual.AsProjection().Equals(expected.AsProjection()),
                _ => false,
            };
            if (!same) return false;
        }
        return true;
    }

    private static System.Collections.Generic.Dictionary<string, Variant> AdditionalMath(bool edited) => new()
    {
        ["bounds"] = edited ? new Rect2(-1.5f, 2.25f, 3, 7) : new Rect2(0.25f, -0.5f, 4, 2),
        ["weights"] = edited ? new Vector4(2, -0.25f, 0.5f, 1) : new Vector4(-0.5f, 0.25f, 1, -2),
        ["grid"] = edited ? new Vector4I(int.MaxValue, 5, -7, int.MinValue) : new Vector4I(int.MinValue, -3, 2, int.MaxValue),
        ["rotation"] = edited ? new Quaternion(0.5f, -0.5f, 0.5f, 0.5f) : new Quaternion(0, 0, 0, 1),
        ["clip_plane"] = edited ? new Plane(0, -1, 0, 1.25f) : new Plane(1, 0, 0, -2.5f),
        ["volume"] = edited ? new Aabb(new Vector3(-5, 0.5f, -2), new Vector3(6, 4, 2)) : new Aabb(new Vector3(1, 2, 3), new Vector3(4, 5, 6)),
        ["canvas"] = edited ? new Transform2D(new Vector2(0, 1), new Vector2(-1, 0), new Vector2(-2, 2.5f)) : new Transform2D(new Vector2(1, 0), new Vector2(0, 2), new Vector2(3, -4)),
        ["axes"] = edited ? new Basis(new Vector3(2, 0, -0.25f), new Vector3(0.5f, 3, 0), new Vector3(0, 0.25f, 4)) : new Basis(new Vector3(1, 0.25f, 0), new Vector3(0, 2, 0.5f), new Vector3(0.5f, 0, 3)),
        ["pose"] = edited ? new Transform3D(new Vector3(2, 0, -0.25f), new Vector3(0.5f, 3, 0), new Vector3(0, 0.25f, 4), new Vector3(-1, 2.5f, -4)) : new Transform3D(new Vector3(1, 0.25f, 0), new Vector3(0, 2, 0.5f), new Vector3(0.5f, 0, 3), new Vector3(2, -4, 6.25f)),
        ["frustum"] = edited ? new Projection(new Vector4(2, 0.5f, 0, 0), new Vector4(0, 3, -0.25f, 0), new Vector4(0, 0, 4, -1), new Vector4(0, 0, -3, 1)) : new Projection(new Vector4(1, 0, 0.25f, 0), new Vector4(0, 2, 0, 0), new Vector4(0, 0, 3, -1), new Vector4(0, 0, -2, 1)),
    };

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
