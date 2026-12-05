using Godot;

public partial class AnimationTrackValuesReference : Node
{
    private Resource _first;
    private Resource _sampled;
    private Variant _packet;

    public bool read_tracks(Animation animation)
    {
        _first = animation.TrackGetKeyValue(0, 0).AsGodotObject() as Resource;
        _sampled = animation.ValueTrackInterpolate(0, 0.25).AsGodotObject() as Resource;
        _packet = animation.TrackGetKeyValue(1, 0);
        return _first is Gradient && _sampled == _first && PayloadOk();
    }

    public bool edit_track_indices(Animation animation)
    {
        int first = animation.AddTrack(Animation.TrackType.Value);
        int second = animation.AddTrack(Animation.TrackType.Value);
        animation.TrackInsertKey(first, 0.0, "first");
        animation.TrackInsertKey(second, 0.0, "second");
        animation.TrackInsertKey(second, 1.0, "end");
        animation.TrackSetKeyValue(second, 0, "edited");
        animation.TrackSwap(first, second);
        return animation.TrackGetKeyValue(first, 0).AsString() == "edited" &&
            animation.TrackGetKeyCount(first) == 2 && animation.TrackGetKeyValue(second, 0).AsString() == "first";
    }

    public bool author_value_snapshots(Animation source, Animation destination)
    {
        using Variant initial = source.TrackGetKeyValue(0, 0);
        using Variant updated = source.TrackGetKeyValue(0, 1);
        return destination.TrackInsertKey(0, 0.0, initial) == 0 &&
            destination.TrackInsertKey(0, 0.25, initial, 0.5f) == 1 &&
            SetSecondValue(destination, updated) && destination.TrackGetKeyTransition(0, 1) == 0.5f;
    }

    private static bool SetSecondValue(Animation destination, Variant updated)
    {
        destination.TrackSetKeyValue(0, 1, updated);
        return destination.TrackGetKeyCount(0) == 2;
    }

    private bool PayloadOk()
    {
        if (_packet.VariantType != Variant.Type.Dictionary)
            return false;
        var dictionary = _packet.AsGodotDictionary();
        Variant packed = dictionary["packed"];
        byte[] bytes = packed.AsByteArray();
        return packed.VariantType == Variant.Type.PackedByteArray && bytes.Length == 2 &&
            bytes[0] == 32 && bytes[1] == 255 && dictionary["typed"].AsGodotDictionary()[-2L].AsString() == "frame";
    }

    public bool survived() => IsInstanceValid(_first) && IsInstanceValid(_sampled) && PayloadOk();

    public bool release_tracks()
    {
        if (!IsInstanceValid(_first) || _sampled != _first)
            return false;
        _first.Dispose();
        _first = null;
        _sampled = null;
        _packet = default;
        return true;
    }
}
