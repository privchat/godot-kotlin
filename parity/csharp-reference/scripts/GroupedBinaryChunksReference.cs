using Godot;
using Godot.Collections;

public partial class GroupedBinaryChunksReference : Resource
{
    private Dictionary<string, Array<byte[]>> _groups = new();

    [Export]
    public Dictionary<string, Array<byte[]>> groups
    {
        get => Copy(_groups);
        set => _groups = Copy(value);
    }

    public Dictionary<string, Array<byte[]>> echo_groups(Dictionary<string, Array<byte[]>> input) => Copy(input);

    public bool apply_group(GltfState state, string name)
    {
        if (!_groups.TryGetValue(name, out var buffers))
            return false;
        state.Buffers = buffers;
        return true;
    }

    private static Dictionary<string, Array<byte[]>> Copy(Dictionary<string, Array<byte[]>> source)
    {
        var copy = new Dictionary<string, Array<byte[]>>();
        foreach (var (name, rows) in source)
        {
            var packed = new Array<byte[]>();
            foreach (var row in rows)
                packed.Add(row);
            copy[name] = packed;
        }
        return copy;
    }
}
