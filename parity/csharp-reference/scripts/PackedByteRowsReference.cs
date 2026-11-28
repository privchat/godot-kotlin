using Godot;
using Godot.Collections;

public partial class PackedByteRowsReference : Resource
{
    [Export] public Array<byte[]> chunks { get; set; } = new();
    private Dictionary<string, byte[]> namedChunks = new();

    [Export]
    public Dictionary<string, byte[]> chunksByName
    {
        get => CopyNamedChunks(namedChunks);
        set => namedChunks = CopyNamedChunks(value);
    }

    public Array<byte[]> echo_chunks(Array<byte[]> input)
    {
        var copy = new Array<byte[]>();
        foreach (byte[] row in input)
            copy.Add((byte[])row.Clone());
        return copy;
    }

    public Dictionary<string, byte[]> echo_named_chunks(Dictionary<string, byte[]> input) => CopyNamedChunks(input);

    private static Dictionary<string, byte[]> CopyNamedChunks(Dictionary<string, byte[]> input)
    {
        var copy = new Dictionary<string, byte[]>();
        foreach (var entry in input)
            copy.Add(entry.Key, (byte[])entry.Value.Clone());
        return copy;
    }

    public bool apply_named_chunks(GltfState target, Array<string> order)
    {
        if (order.Count > namedChunks.Count)
            return false;
        var seen = new System.Collections.Generic.HashSet<string>();
        var buffers = new Array<byte[]>();
        foreach (string name in order)
        {
            if (!seen.Add(name) || !namedChunks.TryGetValue(name, out byte[] bytes))
                return false;
            buffers.Add(bytes);
        }
        target.Buffers = buffers;
        return true;
    }

    public void apply_chunks(GltfState target) => target.Buffers = chunks;
}
