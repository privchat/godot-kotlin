using Godot;

public partial class XrInterfaceExtensionReference : XRInterfaceExtension
{
    public override Vector3[] _GetPlayArea() =>
        new Vector3[] { new(-2, 0, 1), new(3, 0, -1) };

    public override double[] _GetProjectionForView(uint view, double aspect, double zNear, double zFar) =>
        new double[] { view, 0, 0, 0, 0, aspect, 0, 0, 0, 0, zNear, 0, 0, 0, 0, zFar };

    private bool _initialized;

    public override bool _IsInitialized() => _initialized;

    public override bool _Initialize()
    {
        _initialized = true;
        return true;
    }

    public override void _Uninitialize() => _initialized = false;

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
