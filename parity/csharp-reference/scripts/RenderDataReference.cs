using Godot;

public partial class RenderDataReference : RenderDataExtension
{
    private RenderSceneBuffers _buffers;
    private RenderSceneData _scene;
    private Rid _environment;
    private Rid _camera;

    public void kotlin_offer(RenderSceneBuffers buffers, RenderSceneData scene, Rid environment, Rid camera)
    {
        _buffers = buffers;
        _scene = scene;
        _environment = environment;
        _camera = camera;
    }

    public bool kotlin_verify_bound_getters() =>
        GetRenderSceneBuffers() == _buffers && GetRenderSceneData() == _scene
        && GetEnvironment() == _environment && GetCameraAttributes() == _camera;

    public override RenderSceneBuffers _GetRenderSceneBuffers() => _buffers;

    public override RenderSceneData _GetRenderSceneData() => _scene;

    public override Rid _GetEnvironment() => _environment;

    public override Rid _GetCameraAttributes() => _camera;
}
