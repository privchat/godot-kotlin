using Godot;

public partial class MovieCaptureReference : MovieWriter
{
    private string _path = "";
    private long _frames;
    private bool _audible;
    private bool _valid = true;

    public override bool _HandlesFile(string path)
    {
        bool matches = path.EndsWith(".kcap", System.StringComparison.Ordinal);
        GD.Print("SCRIPT_CAPTURE_HANDLES matched=", Lower(matches));
        return matches;
    }

    public override string[] _GetSupportedExtensions() => new[] { "kcap" };
    public override uint _GetAudioMixRate() => 48_000;
    public override AudioServer.SpeakerMode _GetAudioSpeakerMode() => AudioServer.SpeakerMode.ModeStereo;

    public override Error _WriteBegin(Vector2I size, uint fps, string basePath)
    {
        _path = basePath;
        _valid = size.X == 160 && size.Y == 90 && fps == 30;
        GD.Print($"SCRIPT_CAPTURE_BEGIN width={size.X} height={size.Y} fps={fps}");
        return _valid ? Error.Ok : Error.InvalidParameter;
    }

    public Error _write_frame_samples(Image image, int[] samples)
    {
        int width = image.GetWidth();
        int height = image.GetHeight();
        Color pixel = image.GetPixel(80, 45);
        string color = pixel.R > 0.9f && pixel.G < 0.1f ? "red"
            : pixel.G > 0.9f && pixel.R < 0.1f ? "green" : "other";
        bool saved = image.SavePng($"{_path}.{_frames}.png") == Error.Ok;
        if (!_audible)
            _audible = System.Array.Exists(samples, sample => sample != 0);
        _valid = _valid && width == 160 && height == 90 && samples.Length == 3200 && saved;
        GD.Print($"SCRIPT_CAPTURE_FRAME index={_frames} width={width} height={height} samples={samples.Length} color={color} saved={Lower(saved)}");
        _frames++;
        return _valid ? Error.Ok : Error.InvalidData;
    }

    public override void _WriteEnd()
    {
        using var output = FileAccess.Open(_path, FileAccess.ModeFlags.Write);
        string summary = $"frames={_frames} audible={Lower(_audible)} valid={Lower(_valid)}";
        bool written = output?.StoreString(summary) ?? false;
        GD.Print($"SCRIPT_CAPTURE_END {summary} written={Lower(written)}");
    }

    private static string Lower(bool value) => value ? "true" : "false";
}
