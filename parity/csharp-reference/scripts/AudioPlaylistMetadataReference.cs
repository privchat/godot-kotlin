using System.Collections.Generic;
using Godot;

public partial class AudioPlaylistMetadataReference : AudioStream
{
    private double _bpm;
    private int _beats;
    private double _duration;
    private readonly List<string> _calls = new();

    public string kotlin_state() => "script=KotlinAudioPlaylistMetadata";

    public void kotlin_configure_metadata(double bpm, int beats, double duration)
    {
        _bpm = bpm;
        _beats = beats;
        _duration = duration;
        _calls.Clear();
    }

    public string kotlin_metadata_trace() => string.Join(",", _calls);

    public override double _GetBpm()
    {
        if (!GodotThread.IsMainThread())
            return 0;
        _calls.Add("bpm");
        return _bpm;
    }

    public override int _GetBeatCount()
    {
        if (!GodotThread.IsMainThread())
            return 0;
        _calls.Add("beats");
        return _beats;
    }

    public override double _GetLength()
    {
        if (!GodotThread.IsMainThread())
            return 0;
        _calls.Add("length");
        return _duration;
    }
}
