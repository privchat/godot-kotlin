using Godot;
using Godot.Collections;

public partial class Float32RowReference : Resource
{
    [Export] public Array<Array<float>> rows = new() { new Array<float> { 0.125f } };
    [Export] public Dictionary<string, Array<float>> strings = new() { { "original", new Array<float> { 0.125f } } };
    [Export] public Dictionary<long, Array<float>> integers = new() { { 9, new Array<float> { 0.125f } } };
    [Export] public Dictionary<Godot.Error, Array<float>> errors = new() { { Godot.Error.Unavailable, new Array<float> { 0.125f } } };

    [Export] public Dictionary<ulong, Array<float>> unsignedKeys = new() { { ulong.MaxValue, new Array<float> { 0.125f } } };

    public Array<float> unsigned_lookup(long key) => unsignedKeys[unchecked((ulong)key)];
    public Dictionary<ulong, Array<float>> echo_unsigned_keys(Dictionary<ulong, Array<float>> values) => CopyMap(values);

    public string kotlin_state() => "script=Float32Rows";

    private static Array<float> Copy(Array<float> values)
    {
        var copy = new Array<float>();
        foreach (float value in values)
            copy.Add(value);
        return copy;
    }

    private static Dictionary<TKey, Array<float>> CopyMap<[MustBeVariant] TKey>(Dictionary<TKey, Array<float>> source)
    {
        var copy = new Dictionary<TKey, Array<float>>();
        foreach (var pair in source)
            copy.Add(pair.Key, Copy(pair.Value));
        return copy;
    }

    public Array<Array<float>> echo_rows(Array<Array<float>> values)
    {
        var copy = new Array<Array<float>>();
        foreach (var row in values)
            copy.Add(Copy(row));
        return copy;
    }

    public Dictionary<string, Array<float>> echo_strings(Dictionary<string, Array<float>> values) => CopyMap(values);
    public Dictionary<long, Array<float>> echo_integers(Dictionary<long, Array<float>> values) => CopyMap(values);
    public Dictionary<Godot.Error, Array<float>> echo_errors(Dictionary<Godot.Error, Array<float>> values) => CopyMap(values);
}
