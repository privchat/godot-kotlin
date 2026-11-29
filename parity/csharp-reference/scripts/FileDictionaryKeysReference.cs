using Godot;
using FileAccess = Godot.FileAccess;

public partial class FileDictionaryKeysReference : Node
{
    public bool copy_dictionary(string source, string target)
    {
        Variant value;
        using (var input = FileAccess.Open(source, FileAccess.ModeFlags.Read))
        {
            if (input == null)
                return false;
            value = input.GetVar();
            input.Close();
        }
        if (value.VariantType != Variant.Type.Dictionary)
            return false;

        var dictionary = value.AsGodotDictionary();
        bool width = dictionary[long.MinValue].AsString() == "min" && dictionary[long.MaxValue].AsString() == "max";
        bool disjoint = dictionary[7L].AsString() == "integer" && dictionary["7"].AsString() == "text";
        var nested = dictionary["nested"].AsGodotArray();
        bool nestedKey = nested.Count == 1 && nested[0].AsGodotDictionary()[-9L].AsString() == "inside";
        bool nil = dictionary.ContainsKey(0L) && dictionary[0L].VariantType == Variant.Type.Nil;
        using var output = FileAccess.Open(target, FileAccess.ModeFlags.Write);
        if (output == null)
            return false;
        bool stored = width && disjoint && nestedKey && nil && output.StoreVar(value);
        output.Close();
        return stored;
    }
}
