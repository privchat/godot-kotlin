using Godot;
using Godot.Collections;

public partial class NamedFlatPackedIntegralsReference : Resource
{
    private Dictionary<StringName, byte[]> _chunks = new();

    [Export]
    public Dictionary<StringName, byte[]> chunks
    {
        get => Copy(_chunks);
        set => _chunks = Copy(value);
    }

    public Dictionary<StringName, byte[]> echo_chunks(Dictionary<StringName, byte[]> input) => Copy(input);

    private Dictionary<StringName, int[]> _indices = new();

    [Export]
    public Dictionary<StringName, int[]> indices
    {
        get => Copy(_indices);
        set => _indices = Copy(value);
    }

    public Dictionary<StringName, int[]> echo_indices(Dictionary<StringName, int[]> input) => Copy(input);

    private Dictionary<StringName, long[]> _identifiers = new();

    [Export]
    public Dictionary<StringName, long[]> identifiers
    {
        get => Copy(_identifiers);
        set => _identifiers = Copy(value);
    }

    public Dictionary<StringName, long[]> echo_identifiers(Dictionary<StringName, long[]> input) => Copy(input);

    public bool apply_chunk(GltfState state, StringName name)
    {
        if (!_chunks.TryGetValue(name, out var chunk))
            return false;
        state.Buffers = new Array<byte[]> { (byte[])chunk.Clone() };
        return true;
    }

    private static Dictionary<StringName, byte[]> Copy(Dictionary<StringName, byte[]> source)
    {
        var result = new Dictionary<StringName, byte[]>();
        foreach (var (name, row) in source)
            result[name] = (byte[])row.Clone();
        return result;
    }

    private static Dictionary<StringName, int[]> Copy(Dictionary<StringName, int[]> source)
    {
        var result = new Dictionary<StringName, int[]>();
        foreach (var (name, row) in source)
            result[name] = (int[])row.Clone();
        return result;
    }

    private static Dictionary<StringName, long[]> Copy(Dictionary<StringName, long[]> source)
    {
        var result = new Dictionary<StringName, long[]>();
        foreach (var (name, row) in source)
            result[name] = (long[])row.Clone();
        return result;
    }
}
