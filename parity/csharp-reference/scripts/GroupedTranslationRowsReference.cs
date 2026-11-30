using Godot;
using Godot.Collections;

public partial class GroupedTranslationRowsReference : Resource
{
    private Dictionary<string, Array<string[]>> _messages = new();

    [Export]
    public Dictionary<string, Array<string[]>> messages
    {
        get => CopyRows(_messages);
        set => _messages = CopyRows(value);
    }

    public Dictionary<string, Array<string[]>> echo_messages(Dictionary<string, Array<string[]>> input) => CopyRows(input);

    public bool apply_locale(Translation target, string locale, int index)
    {
        if (!_messages.TryGetValue(locale, out var rows) || index < 0 || index >= rows.Count)
            return false;
        var row = rows[index];
        if (row.Length != 2 || row[0].Length == 0 || row[1].Length == 0)
            return false;
        target.Locale = locale;
        target.AddMessage("Save", row[0], "menu");
        target.AddMessage("Quit", row[1], "menu");
        return true;
    }

    private static Dictionary<string, Array<T>> CopyRows<[MustBeVariant] T>(Dictionary<string, Array<T>> input)
    {
        var copy = new Dictionary<string, Array<T>>();
        foreach (var (name, rows) in input)
        {
            var packed = new Array<T>();
            foreach (var row in rows)
                packed.Add(row);
            copy[name] = packed;
        }
        return copy;
    }
}
