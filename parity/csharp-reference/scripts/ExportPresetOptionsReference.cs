using Godot;
using Godot.Collections;

[Tool]
public partial class ExportPresetOptionsReference : EditorExportPlatformExtension
{
    private static readonly StringName EnabledOption = new("probe/enabled");
    private static readonly StringName TitleOption = new("probe/title");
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
