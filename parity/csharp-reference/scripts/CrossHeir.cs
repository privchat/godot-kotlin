// Shared typed-node and script inheritance checks in cross_script_probe.gd.
using Godot;

public partial class CrossHeir : CrossTarget
{
    public override string kotlin_state() => $"script=CrossHeir {base.kotlin_state()}";

    public string kotlin_heir() => $"heir of {label}";
}