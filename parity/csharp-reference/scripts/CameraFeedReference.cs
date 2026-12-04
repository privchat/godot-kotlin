using Godot;
using Godot.Collections;

public partial class CameraFeedReference : CameraFeed
{
    private bool _allowActivation;
    private bool _isStarted;
    private long _formatMode;
    private int _activationCalls;
    private int _deactivationCalls;
    private int _formatQueries;
    private long _selectedPlane;
    private string _selectedFormatSnapshot = "";
    private long _formatCalls;

    public void kotlin_camera_options(bool allowActivation, long formatMode)
    {
        _allowActivation = allowActivation;
        _formatMode = formatMode;
    }

    public string kotlin_camera_state() => $"{_activationCalls}:{_deactivationCalls}:{_formatQueries}:{_selectedPlane}";

    public override bool _ActivateFeed()
    {
        _activationCalls++;
        _isStarted = _allowActivation;
        return _allowActivation;
    }

    public override void _DeactivateFeed()
    {
        _deactivationCalls++;
        _isStarted = false;
    }

    public long kotlin_format_calls() => _formatCalls;

    public string kotlin_format_snapshot() => _selectedFormatSnapshot;

    public override bool _SetFormat(int index, Dictionary parameters)
    {
        _formatCalls++;
        if (_isStarted || index != 0 || !parameters.TryGetValue("plane", out var value) ||
            value.VariantType != Variant.Type.Int)
            return false;

        long plane = value.AsInt64();
        if (plane < 1 || plane > 2)
            return false;
        var snapshot = "";
        if (parameters.Count != 1)
        {
            if (parameters.Count != 3 || !parameters.TryGetValue("output", out var output) ||
                output.VariantType != Variant.Type.String || output.AsString() is not ("separate" or "grayscale" or "copy") ||
                !parameters.TryGetValue("tuning", out var tuningValue) || tuningValue.VariantType != Variant.Type.Dictionary)
                return false;

            var tuning = tuningValue.AsGodotDictionary();
            if (tuning.Count != 3 || !tuning.TryGetValue("gain", out var gain) || gain.VariantType != Variant.Type.Float ||
                !double.IsFinite(gain.AsDouble()) || gain.AsDouble() < 0.0 || gain.AsDouble() > 1.0 ||
                !tuning.TryGetValue("enabled", out var enabled) || enabled.VariantType != Variant.Type.Bool ||
                !tuning.TryGetValue("samples", out var samplesValue) || samplesValue.VariantType != Variant.Type.Array)
                return false;

            var samples = samplesValue.AsGodotArray();
            if (samples.Count != 3 || samples[0].VariantType != Variant.Type.Int || samples[0].AsInt64() != 1 ||
                samples[1].VariantType != Variant.Type.Nil || samples[2].VariantType != Variant.Type.String ||
                samples[2].AsString() != "ok")
                return false;
            var gainText = gain.AsDouble().ToString(System.Globalization.CultureInfo.InvariantCulture);
            snapshot = $"{plane}:{output.AsString()}:{gainText}:{(enabled.AsBool() ? "true" : "false")}:{samples[2].AsString()}";
        }
        _selectedPlane = plane;
        _selectedFormatSnapshot = snapshot;
        return true;
    }

    public override Array _GetFormats()
    {
        _formatQueries++;
        if (_formatMode != 0)
            return new Array(); // Same deliberate empty response, without Kotlin's descriptor validation.
        return new Array
        {
            new Dictionary { { "width", 320 }, { "height", 200 }, { "format", "RGB" } },
            new Dictionary
            {
                { "width", 640 }, { "height", 360 }, { "format", "YUV" },
                { "frame_numerator", 1 }, { "frame_denominator", 30 },
            },
        };
    }
}
