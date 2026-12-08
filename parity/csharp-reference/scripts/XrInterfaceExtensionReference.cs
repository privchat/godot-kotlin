using System;
using Godot;

public partial class XrInterfaceExtensionReference : XRInterfaceExtension
{
    public override Vector3[] _GetPlayArea() =>
        new Vector3[] { new(-2, 0, 1), new(3, 0, -1) };

    private uint _projectionView;
    private uint _transformView;

    public override double[] _GetProjectionForView(uint view, double aspect, double zNear, double zFar)
    {
        _projectionView = view;
        return new double[] { view, 0, 0, 0, 0, aspect, 0, 0, 0, 0, zNear, 0, 0, 0, 0, zFar };
    }

    public override Transform3D _GetTransformForView(uint view, Transform3D camera)
    {
        _transformView = view;
        camera.Origin += new Vector3(0.25f, 0.5f, 1);
        return camera;
    }

    public bool kotlin_view_uint32_inputs()
    {
        var camera = new Transform3D(Basis.Identity, new Vector3(2, 3, 4));
        var low = GetProjectionForView(0, 1.5, 0.125, 8);
        var lowTransform = GetTransformForView(0, camera);
        var zero = _projectionView == 0 && _transformView == 0 && low.X.X == 0 &&
            lowTransform == new Transform3D(Basis.Identity, new Vector3(2.25f, 3.5f, 5));
        var high = GetProjectionForView(uint.MaxValue, 1.5, 0.125, 8);
        var highTransform = GetTransformForView(uint.MaxValue, camera);
        return zero && _projectionView == uint.MaxValue && _transformView == uint.MaxValue &&
            high.Y.Y == 1.5f && highTransform == lowTransform;
    }

    private bool _initialized;
    private bool _anchorDetection;
    private PlayAreaMode _playMode;
    private static readonly StringName InterfaceName = new("Kotlin XR test interface");

    private long _hapticCount;
    private string _hapticAction = "";
    private string _hapticTracker = "";
    private double[] _hapticValues = System.Array.Empty<double>();

    public override void _TriggerHapticPulse(
        string actionName, StringName trackerName, double frequency, double amplitude, double durationSec, double delaySec)
    {
        _hapticCount += 1;
        _hapticAction = actionName;
        _hapticTracker = trackerName.ToString();
        _hapticValues = new[] { frequency, amplitude, durationSec, delaySec };
    }

    public void kotlin_emit_haptic(
        string action, StringName tracker, double frequency, double amplitude, double duration, double delay) =>
        TriggerHapticPulse(action, tracker, frequency, amplitude, duration, delay);

    public bool kotlin_haptic_matches(long count, string action, StringName tracker, double[] values) =>
        _hapticCount == count && _hapticAction == action && _hapticTracker == tracker.ToString()
        && _hapticValues.AsSpan().SequenceEqual(values);

    private Transform3D _cameraTransform = Transform3D.Identity;
    private long _cameraTransformReads;

    public void kotlin_set_camera_transform(Transform3D transform) => _cameraTransform = transform;

    public long kotlin_camera_transform_reads() => _cameraTransformReads;

    public override Transform3D _GetCameraTransform()
    {
        _cameraTransformReads += 1;
        return _cameraTransform;
    }

    private static readonly StringName FixtureGrip = new("fixture/grip");
    private ulong _frameTrackerId;
    private long _frameCount;

    public void kotlin_set_frame_tracker(XRPositionalTracker tracker) => _frameTrackerId = tracker?.GetInstanceId() ?? 0;

    public long kotlin_xr_frame_count() => _frameCount;

    public override void _Process()
    {
        _frameCount += 1;
        if (_frameTrackerId == 0 || InstanceFromId(_frameTrackerId) is not XRPositionalTracker tracker)
            return;
        kotlin_publish_frame_pose(tracker, _frameCount);
    }

    public void kotlin_publish_frame_pose(XRPositionalTracker tracker, long frame) =>
        tracker.SetPose(FixtureGrip, new Transform3D(Basis.Identity, new Vector3(frame, 2, -3)),
            new Vector3(0.25f, -0.5f, 0.75f), new Vector3(-1, 0.5f, 0.125f), XRPose.TrackingConfidenceEnum.High);

    public void kotlin_invalidate_frame_pose(XRPositionalTracker tracker, StringName name) => tracker.InvalidatePose(name);

    public void kotlin_register_frame_tracker(XRPositionalTracker tracker) => XRServer.AddTracker((XRTracker)tracker);

    public void kotlin_unregister_frame_tracker(XRPositionalTracker tracker) => XRServer.RemoveTracker((XRTracker)tracker);

    public override StringName _GetName() => InterfaceName;
    public override uint _GetCapabilities() => 26;
    public override uint _GetViewCount() => _initialized ? 2u : 1u;
    public override int _GetCameraFeedId() => _initialized ? 7 : 0;
    public override Vector2 _GetRenderTargetSize() => _initialized ? new(640, 480) : Vector2.Zero;
    public override TrackingStatus _GetTrackingStatus() => (TrackingStatus)(_initialized ? 0 : 4);
    public override bool _SupportsPlayAreaMode(PlayAreaMode mode) => (long)mode is 2 or 3;
    public override PlayAreaMode _GetPlayAreaMode() => _playMode;
    public override bool _SetPlayAreaMode(PlayAreaMode mode)
    {
        if (!_initialized || !_SupportsPlayAreaMode(mode))
            return false;
        _playMode = mode;
        return true;
    }
    public override bool _GetAnchorDetectionIsEnabled() => _anchorDetection;
    public override void _SetAnchorDetectionIsEnabled(bool enabled)
    {
        if (_initialized)
            _anchorDetection = enabled;
    }

    public override bool _IsInitialized() => _initialized;

    public override bool _Initialize()
    {
        _initialized = true;
        _playMode = (PlayAreaMode)2;
        return true;
    }

    public override void _Uninitialize()
    {
        _initialized = false;
        _anchorDetection = false;
        _playMode = default;
        _hapticCount = 0;
        _hapticAction = "";
        _hapticTracker = "";
        _hapticValues = System.Array.Empty<double>();
        _cameraTransform = Transform3D.Identity;
        _cameraTransformReads = 0;
    }

    public override Godot.Collections.Dictionary _GetSystemInfo() => _initialized ? new() {
        { new StringName("XRRuntimeName"), "Fixture XR 🧪" },
        { new StringName("XRRuntimeVersion"), "4.8" },
        { new StringName("OpenXRVendorID"), 4294967295L },
        { new StringName("PredictedFramesPerSecond"), 89.5 },
        { new StringName("Stereo"), true },
    } : new();

    public bool kotlin_xr_info_matches()
    {
        using var info = GetSystemInfo();
        using var runtime = new StringName("XRRuntimeName");
        using var vendor = new StringName("OpenXRVendorID");
        using var frames = new StringName("PredictedFramesPerSecond");
        using var stereo = new StringName("Stereo");
        return info.Count == 5 && info[runtime].AsString() == "Fixture XR 🧪"
            && info[vendor].AsInt64() == 4294967295L && info[frames].AsDouble() == 89.5
            && info[stereo].AsBool();
    }

    public override Godot.Collections.Array<Transform3D> _GetCameraOffsets(StringName trackerName) =>
        trackerName == "fixture/stereo" ? new Godot.Collections.Array<Transform3D>
        {
            new(Basis.Identity, new Vector3(-0.125f, 0.25f, 0.5f)),
            new(Basis.Identity, new Vector3(0.125f, 0.25f, 0.5f)),
        } : new();

    public override Godot.Collections.Array<Projection> _GetCameraProjections(
        StringName trackerName, double aspect, double zNear, double zFar) =>
        trackerName == "fixture/stereo" ? new Godot.Collections.Array<Projection>
        {
            new(new Vector4(2, 0, 0, 0), new Vector4(0, (float)aspect, 0, 0),
                new Vector4(0, 0, (float)zNear, 0), new Vector4(-0.125f, 0, 0, (float)zFar)),
            new(new Vector4(3, 0, 0, 0), new Vector4(0, (float)aspect, 0, 0),
                new Vector4(0, 0, (float)zNear, 0), new Vector4(0.125f, 0, 0, (float)zFar)),
        } : new();

    public Vector3[] kotlin_echo_vector3(Vector3[] value) => value;
    public Vector4[] kotlin_echo_vector4(Vector4[] value) => value;
    public long[] kotlin_echo_int64(long[] value) => value;

    public Color[] kotlin_echo_color(Color[] value)
    {
        var output = new Color[value.Length + 1];
        value.CopyTo(output, 0);
        output[^1] = new Color(0.25f, 0.5f, 1.0f, 0.125f);
        return output;
    }
}
