using Godot;

public partial class TextureVolumeReference : Texture3D
{
    private int fixture_width = 4;
    private int fixture_height = 2;
    private int fixture_depth = 2;

    private Image.Format fixture_format = Image.Format.Rgba8;

    public void kotlin_set_fixture_format(long value) => fixture_format = (Image.Format)value;

    public void kotlin_set_fixture_dimensions(int first, int second, int third)
    {
        fixture_width = first;
        fixture_height = second;
        fixture_depth = third;
    }
    public override int _GetWidth() => fixture_width;
    public override int _GetHeight() => fixture_height;
    public override int _GetDepth() => fixture_depth;
    public override Image.Format _GetFormat() => fixture_format;
    public override bool _HasMipmaps() => false;

    public override Godot.Collections.Array<Image> _GetData()
    {
        var first = Image.CreateEmpty(4, 2, false, Image.Format.Rgba8);
        var second = Image.CreateEmpty(4, 2, false, Image.Format.Rgba8);
        first.Fill(Colors.Red);
        second.Fill(Colors.Lime);
        return new() { first, second };
    }
}
