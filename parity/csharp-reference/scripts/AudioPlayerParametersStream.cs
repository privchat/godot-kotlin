using Godot;
using Godot.Collections;

public partial class AudioPlayerParametersStream : AudioStream
{
    private long playbackId;

    public void kotlin_set_playback(long id) => playbackId = id;

    public override AudioStreamPlayback _InstantiatePlayback() =>
        GodotObject.InstanceFromId(unchecked((ulong)playbackId)) as AudioStreamPlayback;

    public override Array<Dictionary> _GetParameterList() => new()
    {
        Parameter("enabled", Variant.Type.Bool, false),
        Parameter("counter", Variant.Type.Int, long.MaxValue),
        Parameter("gain", Variant.Type.Float, 0.125),
        Parameter("label", Variant.Type.String, "行🎮"),
    };

    private static Dictionary Parameter(string name, Variant.Type type, Variant value) =>
        new() { ["name"] = name, ["type"] = (int)type, ["default_value"] = value };
}
