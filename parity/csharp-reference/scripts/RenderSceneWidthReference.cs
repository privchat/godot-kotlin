using Godot;

public partial class RenderSceneWidthReference : RenderSceneDataExtension
{
    private uint _viewCount;
    private Rid _uniform;

    public void kotlin_reply(uint value) => _viewCount = value;

    public void kotlin_offer_uniform(Rid rid) => _uniform = rid;

    public override uint _GetViewCount() => _viewCount;

    public override Transform3D _GetCamTransform() => new(
        new Vector3(1, 0.25f, -0.5f),
        new Vector3(0.75f, 2, 0),
        new Vector3(-0.125f, 0.5f, 3),
        new Vector3(7, -8, 9));

    public override Projection _GetCamProjection() => CameraProjection(2);

    public override Vector3 _GetViewEyeOffset(uint view) => view switch
    {
        0 => new Vector3(-0.25f, 0.5f, 1),
        uint.MaxValue => new Vector3(0.25f, -0.5f, -1),
        _ => Vector3.Zero,
    };

    public override Projection _GetViewProjection(uint view) => view switch
    {
        0 => CameraProjection(3),
        uint.MaxValue => CameraProjection(4),
        _ => CameraProjection(1),
    };

    public override Rid _GetUniformBuffer() => _uniform;

    private static Projection CameraProjection(float scale) => new(
        new Vector4(scale, 0.125f, 0, 0),
        new Vector4(-0.25f, 2, 0.5f, 0),
        new Vector4(0, 0.25f, 3, -1),
        new Vector4(-0.5f, 1, -2, 1));
}
