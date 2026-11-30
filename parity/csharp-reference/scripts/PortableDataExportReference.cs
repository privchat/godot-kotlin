using System;
using Godot;

[Tool]
public partial class PortableDataExportReference : EditorExportPlatformExtension
{
    private ImageTexture _logo;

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
        ExportData(preset, debug, path, zip: false);

    public override Error _ExportZip(EditorExportPreset preset, bool debug, string path, DebugFlags flags) =>
        ExportData(preset, debug, path, zip: true);

    private Error ExportData(EditorExportPreset preset, bool debug, string path, bool zip)
    {
        var result = Error.InvalidParameter;
        if (HasFeature(preset) && path.EndsWith(zip ? ".zip" : ".pck", StringComparison.Ordinal))
        {
            using var archive = zip ? SaveZip(preset, debug, path) : SavePack(preset, debug, path);
            result = (Error)archive["result"].AsInt32();
        }
        GD.Print($"CSHARP_DATA_EXPORT {(zip ? "zip" : "pack")} {(int)result}");
        return result;
    }

    private static bool HasFeature(EditorExportPreset preset) =>
        Array.Exists(preset.GetCustomFeatures().Split(','), feature => feature.Trim() == "kotlin_pack");
}
