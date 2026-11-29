using System;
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
        bool disjoint = dictionary[7L].AsString() == "integer" && dictionary[7.0].AsString() == "decimal" && dictionary["7"].AsString() == "text";
        var nested = dictionary["nested"].AsGodotArray();
        bool nestedKey = nested.Count == 1 && nested[0].AsGodotDictionary()[-9L].AsString() == "inside";
        bool nil = dictionary.ContainsKey(0L) && dictionary[0L].VariantType == Variant.Type.Nil &&
            dictionary.ContainsKey(0.0) && dictionary[0.0].VariantType == Variant.Type.Nil;
        var floats = dictionary["floats"].AsGodotDictionary();
        bool negativeZero = false;
        bool nanPayload = false;
        foreach (var key in floats.Keys)
        {
            long bits = BitConverter.DoubleToInt64Bits(key.AsDouble());
            negativeZero |= bits == long.MinValue;
            nanPayload |= bits == 0x7ff8000000000001L;
        }
        bool floating = floats[1.0000000000000002].AsString() == "precision" &&
            floats[0.0].AsString() == "zero" && floats[-0.0].AsString() == "zero" &&
            floats[double.NaN].AsString() == "nan" && floats[double.PositiveInfinity].AsString() == "positive" &&
            floats[double.NegativeInfinity].AsString() == "negative" && negativeZero && nanPayload;
        using var output = FileAccess.Open(target, FileAccess.ModeFlags.Write);
        if (output == null)
            return false;
        bool stored = width && disjoint && nestedKey && nil && floating && output.StoreVar(value);
        output.Close();
        return stored;
    }
}
