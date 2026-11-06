// C# counterpart of binding/src/scripts/kotlin/object_virtuals.kt (P5-146). C#'s spelling of `_to_string` is the
// managed `ToString()` override, which CSharpInstance::to_string asks.
using Godot;
using Godot.Collections;

public partial class ObjectVirtuals : Node
{
    private long stringAsks, listAsks, revertAsks;

    public override string ToString()
    {
        stringAsks++;
        return $"ObjectVirtuals(asked={stringAsks})";
    }

    public override Array<Dictionary> _GetPropertyList()
    {
        listAsks++;
        return new Array<Dictionary> { new Dictionary { { "name", "kotlin_speed" }, { "type", (int)Variant.Type.Float }, { "usage", (int)PropertyUsageFlags.Default } } };
    }

    public override bool _PropertyCanRevert(StringName property)
    {
        revertAsks++;
        return property == "kotlin_speed";
    }

    public override Variant _PropertyGetRevert(StringName property) => property == "kotlin_speed" ? 2.5 : default;

    public string kotlin_state() =>
        $"script=ObjectVirtuals strings={KFormat.B(stringAsks > 0)} lists={KFormat.B(listAsks > 0)} reverts={KFormat.B(revertAsks > 0)}";
}
