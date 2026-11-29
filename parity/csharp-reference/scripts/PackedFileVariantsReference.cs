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
        bool typed = snapshots.Count == 12;
        for (int index = 0; typed && index < types.Length; index++)
            typed = snapshots[index].VariantType == types[index];
        bool ordinary = snapshots.Count != 0 && snapshots[^1].VariantType == Variant.Type.Array;

        using var output = FileAccess.Open(target, FileAccess.ModeFlags.Write);
        if (output == null)
            return "write_failed";
        foreach (Variant snapshot in snapshots)
            output.StoreVar(snapshot);
        output.Close();
        return $"typed={(typed ? "true" : "false")} ordinary={(ordinary ? "true" : "false")}";
    }
}
