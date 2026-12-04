using Godot;
using System.Collections.Generic;

public partial class TextureLayerImageReference : TextureLayered
{
    private readonly List<Image> _pending = new();

    public override Image _GetLayerData(int layer)
    {
        if (layer < 0 || layer >= 6)
            return null;
        var image = Image.CreateEmpty(4, 4, false, Image.Format.Rgba8);
        image.Fill(layer % 2 == 0 ? Colors.Blue : Colors.Yellow);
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
