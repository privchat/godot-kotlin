using Godot;
using Godot.Collections;

public partial class NameKeyedIntegerGroupsReference : Resource
{
    private Dictionary<StringName, Dictionary<long, long>> _longLongRequired = new() { [new StringName("默认")] = new Dictionary<long, long> { [9007199254740993L] = -9007199254740993L } };

    [Export]
    public Dictionary<StringName, Dictionary<long, long>> longLongRequired
    {
        get => Copy(_longLongRequired);
        set => _longLongRequired = Copy(value);
    }

    public Dictionary<StringName, Dictionary<long, long>> echo_longLongRequired(Dictionary<StringName, Dictionary<long, long>> value) => Copy(value);

    private Dictionary<StringName, Dictionary<long, Variant>> _longLongOptional = new();

    [Export]
    public Dictionary<StringName, Dictionary<long, Variant>> longLongOptional
    {
        get => Copy(_longLongOptional);
        set => _longLongOptional = Copy(value);
    }

    public Dictionary<StringName, Dictionary<long, Variant>> echo_longLongOptional(Dictionary<StringName, Dictionary<long, Variant>> value) => Copy(value);

    private Dictionary<StringName, Dictionary<long, ulong>> _longULongRequired = new();

    [Export]
    public Dictionary<StringName, Dictionary<long, ulong>> longULongRequired
    {
        get => Copy(_longULongRequired);
        set => _longULongRequired = Copy(value);
    }

    public Dictionary<StringName, Dictionary<long, ulong>> echo_longULongRequired(Dictionary<StringName, Dictionary<long, ulong>> value) => Copy(value);

    private Dictionary<StringName, Dictionary<long, Variant>> _longULongOptional = new();

    [Export]
    public Dictionary<StringName, Dictionary<long, Variant>> longULongOptional
    {
        get => Copy(_longULongOptional);
        set => _longULongOptional = Copy(value);
    }

    public Dictionary<StringName, Dictionary<long, Variant>> echo_longULongOptional(Dictionary<StringName, Dictionary<long, Variant>> value) => Copy(value);

    private Dictionary<StringName, Dictionary<ulong, long>> _ulongLongRequired = new();

    [Export]
    public Dictionary<StringName, Dictionary<ulong, long>> ulongLongRequired
    {
        get => Copy(_ulongLongRequired);
        set => _ulongLongRequired = Copy(value);
    }

    public Dictionary<StringName, Dictionary<ulong, long>> echo_ulongLongRequired(Dictionary<StringName, Dictionary<ulong, long>> value) => Copy(value);

    private Dictionary<StringName, Dictionary<ulong, Variant>> _ulongLongOptional = new();

    [Export]
    public Dictionary<StringName, Dictionary<ulong, Variant>> ulongLongOptional
    {
        get => Copy(_ulongLongOptional);
        set => _ulongLongOptional = Copy(value);
    }

    public Dictionary<StringName, Dictionary<ulong, Variant>> echo_ulongLongOptional(Dictionary<StringName, Dictionary<ulong, Variant>> value) => Copy(value);

    private Dictionary<StringName, Dictionary<ulong, ulong>> _ulongULongRequired = new();

    [Export]
    public Dictionary<StringName, Dictionary<ulong, ulong>> ulongULongRequired
    {
        get => Copy(_ulongULongRequired);
        set => _ulongULongRequired = Copy(value);
    }

    public Dictionary<StringName, Dictionary<ulong, ulong>> echo_ulongULongRequired(Dictionary<StringName, Dictionary<ulong, ulong>> value) => Copy(value);

    private Dictionary<StringName, Dictionary<ulong, Variant>> _ulongULongOptional = new();

    [Export]
    public Dictionary<StringName, Dictionary<ulong, Variant>> ulongULongOptional
    {
        get => Copy(_ulongULongOptional);
        set => _ulongULongOptional = Copy(value);
    }

    public Dictionary<StringName, Dictionary<ulong, Variant>> echo_ulongULongOptional(Dictionary<StringName, Dictionary<ulong, Variant>> value) => Copy(value);

    private static Dictionary<StringName, Dictionary<TKey, TValue>> Copy<[MustBeVariant] TKey, [MustBeVariant] TValue>(
        Dictionary<StringName, Dictionary<TKey, TValue>> source)
    {
        var copy = new Dictionary<StringName, Dictionary<TKey, TValue>>();
        foreach (var (name, group) in source)
        {
            var values = new Dictionary<TKey, TValue>();
            foreach (var (key, value) in group)
                values.Add(key, value);
            copy.Add(name, values);
        }
        return copy;
    }
}
