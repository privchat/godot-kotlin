using Godot;

public partial class TextureLayersReference : TextureLayered
{
    public override int _GetWidth() => 4;
    public override int _GetHeight() => 4;
    public override int _GetLayers() => 6;
    public override uint _GetLayeredType() => (uint)LayeredType.Cubemap;
    public override Image.Format _GetFormat() => Image.Format.Rgba8;
    public override bool _HasMipmaps() => false;

    public override Image _GetLayerData(int layer)
    {
        if (layer < 0 || layer >= _GetLayers())
            return null;
        var face = Image.CreateEmpty(4, 4, false, Image.Format.Rgba8);
        face.Fill(layer % 2 == 0 ? Colors.Blue : Colors.Yellow);
        return face;
    }
}
