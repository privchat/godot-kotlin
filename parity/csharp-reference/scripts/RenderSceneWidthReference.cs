using Godot;

public partial class RenderSceneWidthReference : RenderSceneDataExtension
{
    private uint _viewCount;

    public void kotlin_reply(uint value) => _viewCount = value;

    public override uint _GetViewCount() => _viewCount;
}
