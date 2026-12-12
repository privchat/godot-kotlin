using Godot;

public partial class SpriteBlankFramesReference : Node
{
    public void add_blank(SpriteFrames frames, StringName clip) =>
        frames.AddFrame(clip, null, 2.0f, 1);

    public void clear_frame(SpriteFrames frames, StringName clip) =>
        frames.SetFrame(clip, 2, null, 3.0f);

    public void set_animated_texture_frame(AnimatedTexture animation, int frame, Texture2D texture)
    {
        animation.SetFrameTexture(frame, texture);
        animation.Dispose();
        texture?.Dispose();
    }

    public void settle_managed_references()
    {
        System.GC.Collect();
        System.GC.WaitForPendingFinalizers();
    }
}
