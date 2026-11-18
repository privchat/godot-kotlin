using Godot;
using System;
using System.Collections.Generic;
using System.Globalization;

public partial class SkeletonModifierReference : SkeletonModifier3D
{
    private int _deltaCalls;
    private int _legacyCalls;
    private int _validations;
    private float _offset = 5;
    private bool _writeBones = true;
    private readonly List<string> _asked = new();
    private readonly List<string> _deltas = new();
    private readonly List<string> _changes = new();

    public void kotlin_offset(double offset) => _offset = (float)offset;

    public void kotlin_write(long enabled) => _writeBones = enabled != 0;

    public override void _ProcessModificationWithDelta(double delta)
    {
        _deltaCalls++;
        _asked.Add("d");
        _deltas.Add(delta.ToString("0.0###############", CultureInfo.InvariantCulture));
        var skeleton = GetSkeleton();
        if (_writeBones && skeleton != null)
            skeleton.SetBonePosePosition(0, new Vector3(_offset, 0, 0));
    }

    [Obsolete("Runtime control for the deprecated fallback.")]
    public override void _ProcessModification()
    {
        _legacyCalls++;
        _asked.Add("z");
    }

    public override void _SkeletonChanged(Skeleton3D oldSkeleton, Skeleton3D newSkeleton)
    {
        _asked.Add("c");
        _changes.Add($"{oldSkeleton?.GetInstanceId() ?? 0}>{newSkeleton?.GetInstanceId() ?? 0}");
    }

    public override void _ValidateBoneNames()
    {
        _asked.Add("v");
        _validations++;
    }

    public string kotlin_state() =>
        $"dlt={_deltaCalls} lgc={_legacyCalls} chg={_changes.Count} val={_validations} " +
        $"asked={string.Join(";", _asked)} deltas={string.Join(";", _deltas)} changes={string.Join(";", _changes)}";
}
