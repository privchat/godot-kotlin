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

    private Dictionary<StringName, Array<byte[]>> _nameGroups = new();

    [Export]
    public Dictionary<StringName, Array<byte[]>> nameGroups
    {
        get => Copy(_nameGroups);
        set => _nameGroups = Copy(value);
    }

    public Dictionary<StringName, Array<byte[]>> echo_name_groups(Dictionary<StringName, Array<byte[]>> input) =>
        Copy(input);

    public bool apply_name_group(GltfState state, StringName name)
    {
        if (!_nameGroups.TryGetValue(name, out var buffers))
            return false;
        state.Buffers = buffers;
        return true;
    }

    private static Dictionary<TKey, Array<byte[]>> Copy<[MustBeVariant] TKey>(Dictionary<TKey, Array<byte[]>> source)
    {
        var copy = new Dictionary<TKey, Array<byte[]>>();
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
