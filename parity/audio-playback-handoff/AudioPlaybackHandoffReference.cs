using Godot;
using System.Collections.Generic;

public partial class AudioPlaybackHandoffReference : AudioStream
{
    private AudioStreamWav _source;
    private readonly List<AudioStreamPlayback> _temporary = new();

    public void configure(AudioStreamWav source) => _source = source;

    public override AudioStreamPlayback _InstantiatePlayback()
    {
        var playback = _source.InstantiatePlayback();
        if (playback == null)
            return null;
        _temporary.Add(playback);
        CallDeferred(nameof(ReleaseAuthorPlayers));
        return playback;
    }

    private void ReleaseAuthorPlayers()
    {
        foreach (var playback in _temporary)
            playback.Dispose();
        _temporary.Clear();
    }
}
