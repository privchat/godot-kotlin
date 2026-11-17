using Godot;

public partial class KotlinProbeAudioStream : AudioStream
{
    private long playbackId;

    public void kotlin_set_playback(long id) => playbackId = id;

    public override AudioStreamPlayback _InstantiatePlayback() =>
        playbackId == 0 ? null : GodotObject.InstanceFromId(unchecked((ulong)playbackId)) as AudioStreamPlayback;

    public override double _GetLength() => 12.5;
    public override bool _IsMonophonic() => true;
}
