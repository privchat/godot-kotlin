using Godot;
using System.Collections.Generic;

public partial class TextureImageReference : Texture2D
{
    private readonly List<Image> _pending = new();

    public override Image _GetImage()
    {
        var image = Image.CreateEmpty(4, 2, false, Image.Format.Rgba8);
        _pending.Add(image);
        CallDeferred(nameof(ReleaseImages));
        return image;
    }

    private void ReleaseImages()
    {
        foreach (var image in _pending)
            image.Dispose();
        _pending.Clear();
    }
}
