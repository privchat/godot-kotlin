using Godot;

public partial class ViewportRenderTargetReference : Node
{
    public void configure(SubViewport viewport, Vector2I size)
    {
        viewport.Size = size;
        viewport.TransparentBg = true;
        viewport.RenderTargetClearMode = SubViewport.ClearMode.Always;
        viewport.RenderTargetUpdateMode = SubViewport.UpdateMode.Disabled;
    }

    public ViewportTexture bind_target(SubViewport viewport, Sprite2D sprite, TextureRect hud)
    {
        var image = viewport.GetTexture();
        sprite.Texture = image;
        hud.Texture = image;
        return image;
    }

    public void paint(ColorRect tile, Color color, bool visible)
    {
        tile.Color = color;
        tile.Visible = visible;
    }

    public void schedule(SubViewport viewport, long clear)
    {
        viewport.RenderTargetClearMode = (SubViewport.ClearMode)clear;
        viewport.RenderTargetUpdateMode = SubViewport.UpdateMode.Once;
    }

    public bool readback(ViewportTexture texture, Vector2I expectedSize, Color expectedColor)
    {
        using var image = texture.GetImage();
        return image is not null && image.GetSize() == expectedSize && image.GetPixel(16, 12) == expectedColor;
    }

    public void unbind_target(Sprite2D sprite, TextureRect hud)
    {
        sprite.Texture = null;
        hud.Texture = null;
    }
}
