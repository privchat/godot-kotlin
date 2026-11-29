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
    public bool trusted_metadata(string source, string target)
    {
        using var input = FileAccess.Open(source, FileAccess.ModeFlags.Read);
        if (input == null)
            return false;
        var scripted = input.GetVar(true);
        if (input.GetVar().AsString() != "script-tail")
            return false;
        var ids = input.GetVar();
        var encoded = ids.AsGodotDictionary()["live"].AsGodotObject();
        if (encoded?.GetClass() != "EncodedObjectAsID" || input.GetVar().AsString() != "id-tail")
            return false;
        var schema = input.GetVar(true);
        var nodes = input.GetVar(true);
        var compound = input.GetVar(true);
        if (nodes.AsGodotDictionary()["saved"].AsGodotObject() is not Node3D restored)
            return false;
        try
        {
            using var output = FileAccess.Open(target, FileAccess.ModeFlags.Write);
            return restored.Position == new Vector3(1, 2, 3) && output != null && output.StoreVar(schema, true)
                && output.StoreVar(nodes, true) && output.StoreVar(scripted, true) && output.StoreVar(ids) && output.StoreVar(compound, true);
        }
        finally
        {
            restored.Free();
        }
    }

}
