// C# counterpart of binding/src/scripts/kotlin/range_virtuals.kt (P5-146).
using Godot;

public partial class RangeVirtuals : HSlider
{
    private string changes = "";

    public override void _ValueChanged(double newValue) => changes += $"{(long)newValue};";

    public string kotlin_state() => $"script=RangeVirtuals changes={changes}";
}
