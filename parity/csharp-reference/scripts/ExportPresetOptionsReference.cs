using Godot;
using Godot.Collections;

[Tool]
public partial class ExportPresetOptionsReference : EditorExportPlatformExtension
{
    private static readonly StringName EnabledOption = new("probe/enabled");
    private static readonly StringName TitleOption = new("probe/title");
    private static readonly Basis OriginalBasis =
        new(new Vector3(1, 0.25f, 0), new Vector3(0, 2, 0.5f), new Vector3(0.5f, 0, 3));
    private static readonly Basis SelectedBasis =
        new(new Vector3(2, 0, -0.25f), new Vector3(0.5f, 3, 0), new Vector3(0, 0.25f, 4));
    private static readonly Projection OriginalProjection =
        new(new Vector4(1, 0, 0.25f, 0), new Vector4(0, 2, 0, 0), new Vector4(0, 0, 3, -1), new Vector4(0, 0, -2, 1));
    private static readonly Projection SelectedProjection =
        new(new Vector4(2, 0.5f, 0, 0), new Vector4(0, 3, -0.25f, 0), new Vector4(0, 0, 4, -1), new Vector4(0, 0, -3, 1));
    private int cleanupCount;

    public override void _Cleanup() => ++cleanupCount;
    public int fixture_cleanup_count() => cleanupCount;

    public override string _GetName() => "Preset Options Probe";
    public override string _GetOsName() => "PresetOptionsProbe";
    public override string[] _GetPlatformFeatures() => ["export_preset_options"];
    public override string[] _GetPresetFeatures(EditorExportPreset preset) => [];

    public override Array<Dictionary> _GetExportOptions() => new()
    {
        new Dictionary
        {
            ["name"] = EnabledOption,
            ["type"] = (long)Variant.Type.Bool,
            ["default_value"] = false,
            ["update_visibility"] = true,
        },
        new Dictionary
        {
            ["name"] = TitleOption,
            ["type"] = (long)Variant.Type.String,
            ["default_value"] = "",
            ["required"] = true,
        },
        new Dictionary { ["name"] = "probe/basis", ["type"] = (long)Variant.Type.Basis, ["default_value"] = OriginalBasis },
        new Dictionary { ["name"] = "probe/projection", ["type"] = (long)Variant.Type.Projection, ["default_value"] = OriginalProjection },
    };

    public override bool _GetExportOptionVisibility(EditorExportPreset preset, string option) =>
        option != TitleOption.ToString() || IsEnabled(preset);

    public override string _GetExportOptionWarning(EditorExportPreset preset, StringName option) =>
        option == TitleOption && IsEnabled(preset) && string.IsNullOrEmpty(Title(preset))
            ? "A title is required."
            : "";

    public void dispose_fixture_ref(WeakRef reference)
    {
        using Variant target = reference.GetRef();
        target.AsGodotObject()?.Dispose();
    }

    public override Error _ExportProject(EditorExportPreset preset, bool debug, string path, DebugFlags flags)
    {
        if (!IsEnabled(preset) || string.IsNullOrEmpty(Title(preset)))
            return Error.InvalidParameter;
        using var basis = preset.Get("probe/basis");
        using var projection = preset.Get("probe/projection");
        if (basis.VariantType != Variant.Type.Basis || !basis.AsBasis().Equals(SelectedBasis) ||
            projection.VariantType != Variant.Type.Projection || !projection.AsProjection().Equals(SelectedProjection))
            return Error.InvalidParameter;
        using Dictionary result = SavePack(preset, debug, path);
        return (Error)result["result"].AsInt32();
    }

    private static bool IsEnabled(EditorExportPreset preset)
    {
        using Variant enabled = preset.Get(EnabledOption);
        return enabled.VariantType == Variant.Type.Bool && enabled.AsBool();
    }

    private static string Title(EditorExportPreset preset)
    {
        using Variant title = preset.Get(TitleOption);
        return title.VariantType == Variant.Type.String ? title.AsString() : null;
    }
}
