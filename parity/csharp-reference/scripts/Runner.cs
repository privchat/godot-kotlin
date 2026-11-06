// C# counterpart of binding/src/scripts/kotlin/runner.kt (P2-11). Difference by language: the Kotlin script declares
// base Node2D and reads its owner back as a CharacterBody2D (`asCharacterBody2DOrNull()`); a C# script *is* its
// managed class and cannot downcast `this` to a sibling native class, so it declares the base it moves.
using Godot;

public partial class Runner : CharacterBody2D
{
    [Export] public double speed = 240.0;

    private long frames, collisions;
    private string entered = "";

    // The Kotlin entry answers a connection handle (> 0); C#'s Connect answers an Error. The driver's criterion is
    // "connected", so this answers the connection count on the signal when Connect returned OK.
    public long kotlin_watch(Node area)
    {
        var error = area.Connect(Area2D.SignalName.BodyEntered, Callable.From<Node2D>(body => entered += body.Name + ";"));
        return error == Error.Ok ? area.GetSignalConnectionList(Area2D.SignalName.BodyEntered).Count : -1;
    }

    public override void _PhysicsProcess(double delta)
    {
        frames += 1;
        Velocity = new Vector2((float)speed, 0);
        MoveAndSlide();
        collisions += GetSlideCollisionCount();
    }

    public string kotlin_state() =>
        $"script=Runner frames={frames} x={KFormat.D(Position.X)} wall={KFormat.B(IsOnWall())} " +
        $"collisions_seen={KFormat.B(collisions > 0)} entered={entered}";
}
