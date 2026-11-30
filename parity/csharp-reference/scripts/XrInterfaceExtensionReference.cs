using Godot;

public partial class XrInterfaceExtensionReference : XRInterfaceExtension
{
    public override Vector3[] _GetPlayArea() =>
        new Vector3[] { new(-2, 0, 1), new(3, 0, -1) };

    public override double[] _GetProjectionForView(uint view, double aspect, double zNear, double zFar) =>
        new double[] { view, 0, 0, 0, 0, aspect, 0, 0, 0, 0, zNear, 0, 0, 0, 0, zFar };

    public override bool _IsInitialized() => true;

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
