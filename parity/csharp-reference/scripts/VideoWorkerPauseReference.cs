using Godot;
using System.Threading;

public partial class VideoWorkerPauseReference : VideoStreamPlayback
{
    private int _playing;
    private int _paused;
    private long _workerPaused;
    private long _workerPlaying;
    private long _updates;

    public long kotlin_worker_paused() => Interlocked.Read(ref _workerPaused);
    public long kotlin_worker_playing() => Interlocked.Read(ref _workerPlaying);
    public long kotlin_updates() => _updates;

    public override void _Play() => Volatile.Write(ref _playing, 1);
    public override void _Stop() => Volatile.Write(ref _playing, 0);
    public override bool _IsPlaying() => Volatile.Read(ref _playing) == 1;
    public override void _SetPaused(bool value) => Volatile.Write(ref _paused, value ? 1 : 0);

    public override bool _IsPaused()
    {
        bool paused = Volatile.Read(ref _paused) == 1;
        if (!GodotThread.IsMainThread())
        {
            if (paused)
                Interlocked.Increment(ref _workerPaused);
            else
                Interlocked.Increment(ref _workerPlaying);
        }
        return paused;
    }

    public override int _GetChannels() => 1;
    public override int _GetMixRate() => 24000;

    public override void _Update(double delta)
    {
        if (double.IsFinite(delta) && delta >= 0)
            _updates++;
    }
}
