// C# counterpart of binding/src/scripts/kotlin/pick_area_3d.kt (P5-139).
using System;
using Godot;

public partial class PickArea3D : Area3D
{
    private long enters, exits, picks;
    private long lastShape = -1;
    private bool cameraSeen;
    private double hitZ, normalZ;

    public override void _MouseEnter() => enters++;

    public override void _MouseExit() => exits++;

    public override void _InputEvent(Camera3D camera, InputEvent @event, Vector3 eventPosition, Vector3 normal, int shapeIdx)
    {
        if (@event is not InputEventMouseButton press || !press.Pressed) return;
        picks++;
        lastShape = shapeIdx;
        cameraSeen = camera != null && camera.GetInstanceId() != 0 && camera.Current;
        hitZ = eventPosition.Z;
        normalZ = normal.Z;
    }

    // Math.Round's default (to even) is kotlin.math.round's rule.
    public string kotlin_state() =>
        $"script=PickArea3D enters={enters} exits={exits} picks={picks} shape={lastShape} camera={KFormat.B(cameraSeen)} " +
        $"hitZ={KFormat.D(Math.Round(hitZ * 100) / 100)} normalZ={KFormat.D(Math.Round(normalZ))}";
}
