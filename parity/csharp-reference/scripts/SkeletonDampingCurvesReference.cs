using Godot;

public partial class SkeletonDampingCurvesReference : Node
{
    public void clear_curves(SpringBoneSimulator3D spring, BoneTwistDisperser3D twist, int index)
    {
        spring.SetRadiusDampingCurve(index, null);
        spring.SetStiffnessDampingCurve(index, null);
        spring.SetDragDampingCurve(index, null);
        spring.SetGravityDampingCurve(index, null);
        twist.SetDampingCurve(index, null);
    }
}
