using Godot;
using System.Globalization;

public partial class SkeletonModification2DReference : SkeletonModification2D
{
    private int _setupCalls;
    private int _executeCalls;
    private ulong _stackId;
    private double _lastDelta;

    public override void _SetupModification(SkeletonModificationStack2D stack)
    {
        _setupCalls++;
        _stackId = stack.GetInstanceId();
    }

    public override void _Execute(double delta)
    {
        _executeCalls++;
        _lastDelta = delta;
        var stack = InstanceFromId(_stackId) as SkeletonModificationStack2D;
        var skeleton = stack?.GetSkeleton();
        if (skeleton != null)
        {
            var pose = new Transform2D(0, new Vector2((float)(8 * delta), 0));
            skeleton.SetBoneLocalPoseOverride(0, pose, 1, true);
        }
    }

    public string kotlin_snapshot() =>
        string.Join(",", _setupCalls, _executeCalls, _stackId, _lastDelta.ToString(CultureInfo.InvariantCulture));
}
