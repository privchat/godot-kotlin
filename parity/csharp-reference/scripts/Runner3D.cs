// C# counterpart of binding/src/scripts/kotlin/runner3d.kt (P2-16). The Kotlin script is a GodotScript read back as a
// CharacterBody3D; the C# one declares the CharacterBody3D base (see Runner.cs).
using Godot;

public partial class Runner3D : CharacterBody3D
{
    private long frames;
    private string entered = "";

    public long kotlin_watch(Node area)
    {
        var error = area.Connect(Area3D.SignalName.BodyEntered, Callable.From<Node3D>(body => entered += body.Name + ";"));
        return error == Error.Ok ? area.GetSignalConnectionList(Area3D.SignalName.BodyEntered).Count : -1;
    }

    public override void _PhysicsProcess(double delta)
    {
        frames += 1;
        var v = Velocity;
        Velocity = IsOnFloor() ? Vector3.Zero : new Vector3(0, (float)(v.Y - 9.8 * delta), 0);
        MoveAndSlide();
    }

    public string kotlin_state() =>
        $"script=Runner3D frames={frames} floor={KFormat.B(IsOnFloor())} y={KFormat.D(Position.Y)} entered={entered}";
}
