// C# counterpart of binding/src/scripts/kotlin/physics_virtuals.kt (P5-129).
using Godot;

public partial class PhysicsVirtuals : RigidBody2D
{
    private long integrations;
    private double lastSpeed;

    public override void _IntegrateForces(PhysicsDirectBodyState2D state)
    {
        integrations++;
        state.LinearVelocity = new Vector2(30, 0);
        lastSpeed = state.LinearVelocity.X;
    }

    public long kotlin_names(long self, long frame, long state) => self * 100 + frame * 10 + state;

    public string kotlin_state() => $"script=PhysicsVirtuals integrations={integrations} speed={KFormat.D(lastSpeed)}";
}
