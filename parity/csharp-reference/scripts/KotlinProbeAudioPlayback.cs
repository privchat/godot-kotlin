using Godot;

public partial class KotlinProbeAudioPlayback : AudioStreamPlayback
{
    private double position;
    private bool playing;
    private int starts, stops, seeks;

    public override void _Start(double fromPos)
    {
        position = fromPos;
        playing = true;
        starts++;
    }

    public override void _Stop()
    {
        playing = false;
        stops++;
    }

    public override void _Seek(double time)
    {
        position = time;
        seeks++;
    }

    public override bool _IsPlaying() => playing;
    public override double _GetPlaybackPosition() => position;
    public override int _GetLoopCount() => 3;

    public string kotlin_call_counts() => $"starts={starts} stops={stops} seeks={seeks}";
}
