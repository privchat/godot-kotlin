using Godot;
using Godot.Collections;

public partial class NamedFlatPackedStringsReference : Resource
{
    private Dictionary<StringName, string[]> _plurals = new();

    [Export]
    public Dictionary<StringName, string[]> plurals
    {
        get => Copy(_plurals);
        set => _plurals = Copy(value);
    }

    public Dictionary<StringName, string[]> echo_plurals(Dictionary<StringName, string[]> input) => Copy(input);

    public bool apply_plural(Translation target, StringName message, StringName context)
    {
        if (!_plurals.TryGetValue(message, out var forms) || forms.Length == 0)
            return false;
        foreach (var form in forms)
        {
            if (form.Length == 0)
                return false;
        }
        target.AddPluralMessage(message, forms, context);
        return true;
    }

    private static Dictionary<StringName, string[]> Copy(Dictionary<StringName, string[]> source)
    {
        var result = new Dictionary<StringName, string[]>();
        foreach (var (name, row) in source)
            result[name] = (string[])row.Clone();
        return result;
    }
}
