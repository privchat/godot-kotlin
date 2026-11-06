// C# counterpart of binding/src/scripts/kotlin/physics_virtuals_3d.kt (P5-139).
using Godot;

public partial class PhysicsVirtuals3D : RigidBody3D
{
    private long integrations;
    private double lastSpeed;

    public override void _IntegrateForces(PhysicsDirectBodyState3D state)
    {
        integrations++;
        state.LinearVelocity = new Vector3(0, 0, -4);
        lastSpeed = state.LinearVelocity.Z;
    }

    public string kotlin_state() => $"script=PhysicsVirtuals3D integrations={integrations} speed={KFormat.D(lastSpeed)}";
}
