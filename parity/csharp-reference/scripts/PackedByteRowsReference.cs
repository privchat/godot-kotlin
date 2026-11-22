using Godot;
using Godot.Collections;

public partial class PackedByteRowsReference : Resource
{
    [Export] public Array<byte[]> chunks { get; set; } = new();

    public Array<byte[]> echo_chunks(Array<byte[]> input)
    {
        var copy = new Array<byte[]>();
        foreach (byte[] row in input)
            copy.Add((byte[])row.Clone());
        return copy;
    }

    public void apply_chunks(GltfState target) => target.Buffers = chunks;
}
