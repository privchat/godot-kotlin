using Godot;

[Tool]
public partial class LocalDeviceStatusReference : EditorExportPlatformExtension
{
    private Error _result;
    private int _calls;
    private string _observation = "";
    private bool _offered = true;
    private bool _changed = true;
    private ImageTexture _logo;

    public override void _Initialize()
    {
        using var image = Image.CreateEmpty(2, 2, false, Image.Format.Rgba8);
        _logo = ImageTexture.CreateFromImage(image);
    }

    public override void _Cleanup()
    {
        _logo?.Dispose();
        _logo = null;
    }

    public override string _GetName() => "Local Preview Fixture";
    public override string _GetOsName() => "LocalPreview";
    public override Texture2D _GetLogo() => _logo;
    public override int _GetOptionsCount() => _offered ? 1 : 0;
    public override string _GetOptionLabel(int device) => device == 0 ? "Inert Preview Device" : "";
    public override string[] _GetPlatformFeatures() => [];
    public override string[] _GetPresetFeatures(EditorExportPreset preset) => [];
    public override string[] _GetBinaryExtensions(EditorExportPreset preset) => [];
    public override bool _HasValidExportConfiguration(EditorExportPreset preset, bool debug) => true;
    public override bool _HasValidProjectConfiguration(EditorExportPreset preset) => true;
    public override Error _ExportProject(EditorExportPreset preset, bool debug, string path, DebugFlags flags) =>
        Error.Unavailable;

    public override bool _PollExport()
    {
        bool previous = _changed;
        _changed = false;
        return previous;
    }

    public void configure(int code, bool available)
    {
        _result = (Error)code;
        _offered = available;
        _changed = true;
    }

    public string state() => $"{_calls}:{_observation}";

    public override Error _Run(EditorExportPreset preset, int device, DebugFlags flags)
    {
        ++_calls;
        _observation = $"{preset.GetCustomFeatures()}:{device}:{(long)flags}";
        return _result;
    }
}
