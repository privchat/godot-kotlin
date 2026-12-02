using System;
using Godot;

[Tool]
public partial class PortableDataExportReference : EditorExportPlatformExtension
{
    private ImageTexture _logo;
    private Error? _requestedProbeError;

    private int _deployOptions;
    private bool _deployChanged;

    public void kotlin_configure_deploy_options(int count)
    {
        _deployOptions = count;
        _deployChanged = true;
    }

    public override bool _PollExport()
    {
        bool changed = _deployChanged;
        _deployChanged = false;
        return changed;
    }

    public override int _GetOptionsCount() => _deployOptions;
    public override string _GetOptionLabel(int index) => $"Parity Local Preview {index + 1}";
    public override string _GetOptionTooltip(int index) => $"Preview available on local device {index + 1}";


    public void kotlin_configure_export_probe_error(int code) => _requestedProbeError = (Error)code;

    public override Error _ExportProject(EditorExportPreset preset, bool debug, string path, DebugFlags flags) =>
        _requestedProbeError ?? Error.Failed;


    public override void _Initialize()
    {
        using var image = Image.CreateEmpty(2, 2, false, Image.Format.Rgba8);
        image.Fill(new Color(0.2f, 0.5f, 0.8f, 1f));
        _logo = ImageTexture.CreateFromImage(image);
        GD.Print("CSHARP_DATA_EXPORT initialized");
    }

    public override void _Cleanup()
    {
        _logo?.Dispose();
        _logo = null;
        GD.Print("CSHARP_DATA_EXPORT cleaned");
    }

    public override string _GetName() => "Kotlin Pack";
    public override string _GetOsName() => "KotlinPack";
    public override Texture2D _GetLogo() => _logo;
    public override string[] _GetPlatformFeatures() => ["kotlin_platform"];
    public override string[] _GetPresetFeatures(EditorExportPreset preset) =>
        HasFeature(preset) ? ["kotlin_pack"] : [];

    public override Error _ExportPack(EditorExportPreset preset, bool debug, string path, DebugFlags flags) =>
        _requestedProbeError ?? ExportData(preset, debug, path, zip: false);

    public override Error _ExportZip(EditorExportPreset preset, bool debug, string path, DebugFlags flags) =>
        _requestedProbeError ?? ExportData(preset, debug, path, zip: true);

    public override Error _ExportPackPatch(EditorExportPreset preset, bool debug, string path, string[] patches, DebugFlags flags) =>
        _requestedProbeError ?? ExportData(preset, debug, path, zip: false, patches);

    public override Error _ExportZipPatch(EditorExportPreset preset, bool debug, string path, string[] patches, DebugFlags flags) =>
        _requestedProbeError ?? ExportData(preset, debug, path, zip: true, patches);

    private Error ExportData(EditorExportPreset preset, bool debug, string path, bool zip, string[] patches = null)
    {
        var result = Error.InvalidParameter;
        if (HasFeature(preset) && path.EndsWith(zip ? ".zip" : ".pck", StringComparison.Ordinal))
        {
            using var archive = (zip, patches != null) switch
            {
                (true, true) => SaveZipPatch(preset, debug, path),
                (false, true) => SavePackPatch(preset, debug, path),
                (true, false) => SaveZip(preset, debug, path),
                _ => SavePack(preset, debug, path),
            };
            result = (Error)archive["result"].AsInt32();
        }
        var operation = (zip ? "zip" : "pack") + (patches == null ? "" : "_patch");
        var bases = patches == null ? "" : $" bases={patches.Length}";
        GD.Print($"CSHARP_DATA_EXPORT {operation} {(int)result}{bases}");
        return result;
    }

    private static bool HasFeature(EditorExportPreset preset) =>
        Array.Exists(preset.GetCustomFeatures().Split(','), feature => feature.Trim() == "kotlin_pack");
}
