using Godot;

public partial class TextureLayersReference : TextureLayered
{
    private int fixture_width = 4;
    private int fixture_height = 4;
    private int fixture_layers = 6;

    public void kotlin_set_fixture_dimensions(int first, int second, int third)
    {
        fixture_width = first;
        fixture_height = second;
        fixture_layers = third;
    }
    public override int _GetWidth() => fixture_width;
    public override int _GetHeight() => fixture_height;
    public override int _GetLayers() => fixture_layers;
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
