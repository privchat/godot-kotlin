using System.Collections.Generic;
using Godot;
using FileAccess = Godot.FileAccess;

public partial class PackedFileVariantsReference : Node
{
    public string copy_variants(string source, string target)
    {
        var snapshots = new List<Variant>();
        using (var input = FileAccess.Open(source, FileAccess.ModeFlags.Read))
        {
            if (input == null)
                return "read_failed";
            while (input.GetPosition() < input.GetLength())
                snapshots.Add(input.GetVar());
            input.Close();
        }

        Variant.Type[] types = [
            Variant.Type.PackedByteArray, Variant.Type.PackedInt32Array, Variant.Type.PackedInt64Array,
            Variant.Type.PackedFloat32Array, Variant.Type.PackedFloat64Array, Variant.Type.PackedStringArray,
            Variant.Type.PackedVector2Array, Variant.Type.PackedVector3Array, Variant.Type.PackedColorArray,
            Variant.Type.PackedVector4Array,
        ];
        bool typed = snapshots.Count == 13;
        for (int index = 0; typed && index < types.Length; index++)
            typed = snapshots[index].VariantType == types[index];
        bool ordinary = snapshots.Count != 0 && snapshots[^1].VariantType == Variant.Type.Array;
        bool keyed = snapshots.Count == 13 && snapshots[11].VariantType == Variant.Type.Dictionary;
        if (keyed)
        {
            var dictionary = snapshots[11].AsGodotDictionary();
            for (int index = 0; keyed && index < types.Length; index++)
                keyed = dictionary.TryGetValue(snapshots[index], out var value) && value.AsInt32() == index;
        }

        using var output = FileAccess.Open(target, FileAccess.ModeFlags.Write);
        if (output == null)
            return "write_failed";
        foreach (Variant snapshot in snapshots)
            output.StoreVar(snapshot);
        output.Close();
        return $"typed={(typed ? "true" : "false")} ordinary={(ordinary ? "true" : "false")} keys={(keyed ? "true" : "false")}";
    }
}
