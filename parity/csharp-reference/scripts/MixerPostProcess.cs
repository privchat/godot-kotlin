using Godot;

public partial class MixerPostProcess : AnimationPlayer
{
    private long _calls;
    private bool _valid = true;
    private ulong _targetId;
    private bool _transform = true;

    public void kotlin_configure(long target, bool transform)
    {
        _targetId = (ulong)target;
        _transform = transform;
    }

    public override Variant _PostProcessKeyValue(Animation animation, int track, Variant value, ulong objectId, int objectSubIdx)
    {
        _calls++;
        _valid = _valid && animation.ResourceName == "PostProcessClip" && animation.GetTrackCount() == 2
            && track is 0 or 1 && objectId == _targetId && objectSubIdx == -1;
        if (!_transform)
            return value;

        return value.VariantType switch
        {
            Variant.Type.Float => value.AsDouble() * 2.0 + 1.0,
            Variant.Type.Vector2 => value.AsVector2() + new Vector2(10, -5),
            _ => value
        };
    }

    public string kotlin_state() => $"script=KotlinMixerPostProcess calls={_calls} valid={(_valid ? "true" : "false")}";
}
