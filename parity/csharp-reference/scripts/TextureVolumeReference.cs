using Godot;

public partial class TextureVolumeReference : Texture3D
{
    public override int _GetWidth() => 4;
    public override int _GetHeight() => 2;
    public override int _GetDepth() => 2;
    public override Image.Format _GetFormat() => Image.Format.Rgba8;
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
