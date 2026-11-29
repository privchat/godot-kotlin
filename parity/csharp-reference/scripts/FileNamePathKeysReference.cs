using Godot;
using FileAccess = Godot.FileAccess;

public partial class FileNamePathKeysReference : Node
{
    public bool copy_dictionary(string source, string target)
    {
        Variant payload;
        using (var input = FileAccess.Open(source, FileAccess.ModeFlags.Read))
        {
            if (input == null)
                return false;
            payload = input.GetVar();
            input.Close();
        }
        if (payload.VariantType != Variant.Type.Dictionary)
            return false;
        using var output = FileAccess.Open(target, FileAccess.ModeFlags.Write);
        if (output == null)
            return false;
        bool stored = output.StoreVar(payload);
        output.Close();
        return stored;
    }
}
