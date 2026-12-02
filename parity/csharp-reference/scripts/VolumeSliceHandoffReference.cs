using Godot;

public partial class VolumeSliceHandoffReference : Texture3D
{
    private bool _decline;
    private readonly System.Collections.Generic.List<Image> _owned = new();
    private Godot.Collections.Array<Image> _returned;
    private long[] _ids = System.Array.Empty<long>();

    public void configure_slices(long mode) => _decline = mode == 1;
    public long[] slice_ids() => _ids;

    public override int _GetWidth() => 4;
    public override int _GetHeight() => 2;
    public override int _GetDepth() => 2;
    public override Image.Format _GetFormat() => Image.Format.Rgba8;
    public override bool _HasMipmaps() => false;

    public override Godot.Collections.Array<Image> _GetData()
    {
        var first = Make(Colors.Red);
        var second = Make(Colors.Lime);
        _ids = new[] { (long)first.GetInstanceId(), (long)second.GetInstanceId() };
        _returned = _decline ? new Godot.Collections.Array<Image>() : new() { first, second };
        return _returned;
    }

    public void release_authored_slices()
    {
        _returned?.Clear();
        _returned = null;
        foreach (var image in _owned)
            image.Dispose();
        _owned.Clear();
    }

    public void ReleaseManagedReference() => Dispose();

    private Image Make(Color color)
    {
        var image = Image.CreateEmpty(4, 2, false, Image.Format.Rgba8);
        image.Fill(color);
        _owned.Add(image);
        return image;
    }
}
