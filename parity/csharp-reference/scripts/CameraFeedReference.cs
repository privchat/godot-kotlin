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

    public override bool _SetFormat(int index, Dictionary parameters)
    {
        if (_isStarted || index != 0 || parameters.Count != 1 ||
            !parameters.TryGetValue("plane", out var value) || value.VariantType != Variant.Type.Int)
            return false;
        long plane = value.AsInt64();
        if (plane < 1 || plane > 2)
            return false;
        _selectedPlane = plane;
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
