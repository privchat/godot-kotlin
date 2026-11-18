using Godot;
using System;

public partial class SkeletonModifierLegacyReference : SkeletonModifier3D
{
    private int _calls;

    [Obsolete("Runtime control for the deprecated fallback.")]
    public override void _ProcessModification()
    {
        _calls++;
        var skeleton = GetSkeleton();
        if (skeleton != null)
            skeleton.SetBonePosePosition(0, new Vector3(9, 0, 0));
    }

    public string kotlin_state() => $"dlt=0 lgc={_calls}";
}
