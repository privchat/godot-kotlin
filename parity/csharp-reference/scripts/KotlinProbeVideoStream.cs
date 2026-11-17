using Godot;

public partial class KotlinProbeVideoStream : VideoStream
{
    private ulong playbackId;
    private long requests;

    public void kotlin_set_playback(long id) => playbackId = unchecked((ulong)id);

    public long kotlin_playback_requests() => requests;

    public override VideoStreamPlayback _InstantiatePlayback()
    {
        requests++;
        return playbackId == 0 ? null : GodotObject.InstanceFromId(playbackId) as VideoStreamPlayback;
    }
}
