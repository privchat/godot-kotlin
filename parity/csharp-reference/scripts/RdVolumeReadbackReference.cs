using Godot;

public partial class RdVolumeReadbackReference : Node
{
    public void attach(Texture3Drd volume, Rid source) => volume.TextureRdRid = source;

    public void attach_images(Texture2Drd flat, TextureLayeredRD layered, Rid flatSource, Rid layeredSource)
    {
        flat.TextureRdRid = flatSource;
        layered.TextureRdRid = layeredSource;
    }

    public byte[] flat_data(Texture2Drd texture)
    {
        using var image = texture.GetImage();
        return image?.GetData() ?? System.Array.Empty<byte>();
    }

    public byte[] layer_data(TextureLayeredRD texture, int layer)
    {
        using var image = texture.GetLayerData(layer);
        return image?.GetData() ?? System.Array.Empty<byte>();
    }

    public long[] snapshot(Texture3Drd volume)
    {
        var values = new System.Collections.Generic.List<long>();
        var slices = volume.GetData();
        try
        {
            foreach (var image in slices)
            {
                values.Add(image.GetWidth());
                values.Add(image.GetHeight());
                values.Add((long)image.GetFormat());
                foreach (var value in image.GetData())
                    values.Add(value);
            }
        }
        finally
        {
            foreach (var image in slices)
                image.Dispose();
        }
        return values.ToArray();
    }
}
