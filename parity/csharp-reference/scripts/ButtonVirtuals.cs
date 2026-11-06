// C# counterpart of binding/src/scripts/kotlin/button_virtuals.kt (P5-146).
using Godot;

public partial class ButtonVirtuals : Button
{
    private long presses;
    private string toggles = "";

    public override void _Pressed() => presses++;

    public override void _Toggled(bool toggledOn) => toggles += toggledOn ? "on;" : "off;";

    public string kotlin_state() => $"script=ButtonVirtuals presses={presses} toggles={toggles}";
}
