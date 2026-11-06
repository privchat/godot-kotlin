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

    // C#'s `_ValidateProperty` edits the engine's Dictionary in place (C#'s own form of the same virtual); the Kotlin
    // script answers a changed copy. Only the positive case: a malformed answer has no C# spelling to compare.
    public override void _ValidateProperty(Dictionary property)
    {
        if ((string)property["name"] == "editor_description")
        {
            property["usage"] = (int)PropertyUsageFlags.Storage;
            property["hint_string"] = "kotlin-validated";
        }
    }

    public string kotlin_state() =>
        $"script=ObjectVirtuals strings={KFormat.B(stringAsks > 0)} lists={KFormat.B(listAsks > 0)} reverts={KFormat.B(revertAsks > 0)}";
}
