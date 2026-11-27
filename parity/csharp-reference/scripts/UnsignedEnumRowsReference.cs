using Godot;
using Godot.Collections;

public partial class UnsignedEnumRowsReference : Resource
{
    [Export] public Dictionary<ulong, Array<Error>> errorRows = new()
    {
        { ulong.MaxValue, new Array<Error> { Error.Busy } },
        { 0, new Array<Error>() },
    };

    [Export] public Dictionary<ulong, Array<KeyModifierMask>> modifierRows = new()
    {
        { ulong.MaxValue, new Array<KeyModifierMask> { KeyModifierMask.MaskShift | KeyModifierMask.MaskCtrl } },
        { 0, new Array<KeyModifierMask>() },
    };

    private static Dictionary<ulong, Array<T>> CopyRows<[MustBeVariant] T>(Dictionary<ulong, Array<T>> input)
    {
        var copy = new Dictionary<ulong, Array<T>>();
        foreach (var pair in input)
        {
            var row = new Array<T>();
            foreach (T value in pair.Value)
                row.Add(value);
            copy.Add(pair.Key, row);
        }
        return copy;
    }

    public Dictionary<ulong, Array<Error>> echo_errorRows(Dictionary<ulong, Array<Error>> input) => CopyRows(input);
    public Array<Error> lookup_errorRows(ulong key) => errorRows.TryGetValue(key, out var row) ? row : new Array<Error>();
    public Dictionary<ulong, Array<KeyModifierMask>> echo_modifierRows(Dictionary<ulong, Array<KeyModifierMask>> input) => CopyRows(input);
    public Array<KeyModifierMask> lookup_modifierRows(ulong key) => modifierRows.TryGetValue(key, out var row) ? row : new Array<KeyModifierMask>();
}
