using Godot;

public partial class PhysicsMotionSnapshotsReference : Resource
{
    private readonly record struct Motion(double Safe, double Unsafe, bool Blocked);

    private Motion? _first2D;
    private Motion? _first3D;

    public Variant motion_2d(PhysicsDirectSpaceState2D space, PhysicsShapeQueryParameters2D parameters,
        PhysicsCastMotionResult2D result, bool remember)
    {
        if (!parameters.ShapeRid.IsValid || !parameters.Motion.IsFinite())
            return default;
        var blocked = space.CastMotionInto(parameters, result);
        var motion = new Motion(result.GetSafeFraction(), result.GetUnsafeFraction(), blocked);
        if (remember)
            _first2D = motion;
        return Pack(motion);
    }

    public Variant motion_3d(PhysicsDirectSpaceState3D space, PhysicsShapeQueryParameters3D parameters,
        PhysicsCastMotionResult3D result, bool remember)
    {
        if (!parameters.ShapeRid.IsValid || !parameters.Motion.IsFinite())
            return default;
        var blocked = space.CastMotionInto(parameters, result);
        var motion = new Motion(result.GetSafeFraction(), result.GetUnsafeFraction(), blocked);
        if (remember)
            _first3D = motion;
        return Pack(motion);
    }

    public double[] old_2d() => _first2D is Motion motion ? Pack(motion) : System.Array.Empty<double>();
    public double[] old_3d() => _first3D is Motion motion ? Pack(motion) : System.Array.Empty<double>();

    private static double[] Pack(Motion hit) => new[] { hit.Safe, hit.Unsafe, hit.Blocked ? 1d : 0d };
}
