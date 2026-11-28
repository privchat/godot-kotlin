using Godot;
using Godot.Collections;

public partial class KeyedULongRowsReference : Resource
{
    private static Dictionary<TKey, Array<ulong>> CopyRows<[MustBeVariant] TKey>(Dictionary<TKey, Array<ulong>> input)
    {
        var copy = new Dictionary<TKey, Array<ulong>>();
        foreach (var pair in input)
            copy.Add(pair.Key, new Array<ulong>(pair.Value));
        return copy;
    }

    [Export] public Dictionary<short, Array<ulong>> signedRows = new()
    {
        { short.MinValue, new Array<ulong> { ulong.MaxValue } },
    };

    public Dictionary<short, Array<ulong>> echo_signedRows(Dictionary<short, Array<ulong>> input) => CopyRows(input);
    public Array<ulong> lookup_signedRows(short key) => signedRows.TryGetValue(key, out var row) ? row : new Array<ulong>();

    [Export] public Dictionary<uint, Array<ulong>> boundedRows = new()
    {
        { uint.MaxValue, new Array<ulong> { ulong.MaxValue } },
    };

    public Dictionary<uint, Array<ulong>> echo_boundedRows(Dictionary<uint, Array<ulong>> input) => CopyRows(input);
    public Array<ulong> lookup_boundedRows(uint key) => boundedRows.TryGetValue(key, out var row) ? row : new Array<ulong>();

    [Export] public Dictionary<Error, Array<ulong>> errorRows = new()
    {
        { Error.Busy, new Array<ulong> { ulong.MaxValue } },
    };

    public Dictionary<Error, Array<ulong>> echo_errorRows(Dictionary<Error, Array<ulong>> input) => CopyRows(input);
    public Array<ulong> lookup_errorRows(Error key) => errorRows.TryGetValue(key, out var row) ? row : new Array<ulong>();

    [Export] public Dictionary<KeyModifierMask, Array<ulong>> modifierRows = new()
    {
        { KeyModifierMask.MaskShift, new Array<ulong> { ulong.MaxValue } },
    };

    public Dictionary<KeyModifierMask, Array<ulong>> echo_modifierRows(Dictionary<KeyModifierMask, Array<ulong>> input) => CopyRows(input);
    public Array<ulong> lookup_modifierRows(KeyModifierMask key) => modifierRows.TryGetValue(key, out var row) ? row : new Array<ulong>();
}
