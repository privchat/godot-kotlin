using Godot;
using Godot.Collections;

public partial class NamedTranslationRowsReference : Resource
{
    private Dictionary<string, string[]> _messages = new();

    [Export]
    public Dictionary<string, string[]> messages
    {
        get => CopyRows(_messages);
        set => _messages = CopyRows(value);
    }

    public Dictionary<string, string[]> echo_messages(Dictionary<string, string[]> input) => CopyRows(input);

    public bool apply_locale(Translation target, string locale)
    {
        if (!_messages.TryGetValue(locale, out var row) || row.Length != 2 || row[0].Length == 0 || row[1].Length == 0)
            return false;
        target.Locale = locale;
        target.AddMessage("Save", row[0], "menu");
        target.AddMessage("Quit", row[1], "menu");
        return true;
    }

    private static Dictionary<string, string[]> CopyRows(Dictionary<string, string[]> input)
    {
        var copy = new Dictionary<string, string[]>();
        foreach (var entry in input)
            copy.Add(entry.Key, (string[])entry.Value.Clone());
        return copy;
    }
}
