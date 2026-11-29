using Godot;
using FileAccess = Godot.FileAccess;

public partial class FileDictionaryTypesReference : Node
{
    public bool copy_dictionary(string source, string target)
    {
        Variant header;
        Variant payload;
        using (var input = FileAccess.Open(source, FileAccess.ModeFlags.Read))
        {
            if (input == null)
                return false;
            header = input.GetVar();
            payload = input.GetVar();
            input.Close();
        }
        if (header.VariantType != Variant.Type.Dictionary || payload.VariantType != Variant.Type.Array ||
            payload.AsGodotArray().Count != 5)
            return false;
        using var output = FileAccess.Open(target, FileAccess.ModeFlags.Write);
        if (output == null)
            return false;
        bool stored = output.StoreVar(header) && output.StoreVar(payload);
        output.Close();
        return stored;
    }
}
